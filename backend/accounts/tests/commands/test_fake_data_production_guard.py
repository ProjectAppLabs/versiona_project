"""The fake-data commands run only where the environment says development or test.

Staging is a published site and a missing DJANGO_ENV says nothing, so both refuse.
``--allow-production`` is the deliberate way past it, and ``create_fake_data`` hands
it to the steps it calls.
"""

import importlib
from pathlib import Path

import pytest
from django.conf import settings
from django.core.management import call_command
from django.core.management.base import CommandError

from accounts.models import User
from core.fake_data_guard import FakeDataCommand

# Each fake-data command, with the arguments that make it act.
COMMANDS = {
    'create_fake_data': ('--scenario=e2e',),
    'create_users': ('2',),
    'delete_fake_data': ('--confirm',),
    'e2e_tokens': (),
}
# Commands of the project that touch no fake data, each with its reason.
OTHER_COMMANDS = {'silk_garbage_collect': 'housekeeping of the profiler tables'}


def declare(monkeypatch, environment):
    if environment is None:
        monkeypatch.delenv('DJANGO_ENV', raising=False)
    else:
        monkeypatch.setenv('DJANGO_ENV', environment)


@pytest.mark.django_db
@pytest.mark.parametrize('environment', ['staging', 'production', '', None])
@pytest.mark.parametrize('command', sorted(COMMANDS))
def test_refuses_outside_development_and_writes_nothing(monkeypatch, command, environment):
    """Catches: seeding or wiping the database of a published site, staging included, or of a box that says nothing."""
    User.objects.create(email='keep@example.com')
    declare(monkeypatch, environment)

    with pytest.raises(CommandError) as refused:
        call_command(command, *COMMANDS[command])

    assert f'{command} refuses to run' in str(refused.value)
    assert str(settings.DATABASES['default']['NAME']) in str(refused.value)
    assert list(User.objects.values_list('email', flat=True)) == ['keep@example.com']


@pytest.mark.django_db
@pytest.mark.parametrize('environment', ['development', 'test'])
def test_runs_in_development_and_test(monkeypatch, environment):
    """Catches: a rule so tight that the suite that seeds its own database can no longer do it."""
    declare(monkeypatch, environment)

    call_command('create_fake_data', '--scenario=e2e')

    assert User.objects.filter(email='owner@versiona.test').exists()


@pytest.mark.django_db
def test_allow_production_acts_on_purpose_and_reaches_the_steps(monkeypatch):
    """Catches: the permission given to create_fake_data stopping at the step it calls."""
    declare(monkeypatch, 'staging')

    call_command('create_fake_data', '--users', '2', '--allow-production')

    assert User.objects.count() == 2


@pytest.mark.django_db
def test_delete_fake_data_still_demands_confirm_in_development(monkeypatch):
    """Catches: the new rule replacing the --confirm gate instead of adding to it."""
    declare(monkeypatch, 'development')

    with pytest.raises(CommandError) as exc:
        call_command('delete_fake_data')

    assert 'not confirmed' in str(exc.value)


def test_every_command_of_the_project_is_a_fake_data_one_or_says_why():
    """Catches: a new command that writes fake data without the rule."""
    guarded = {}
    for path in Path(settings.BASE_DIR).glob('*/management/commands/*.py'):
        if path.stem.startswith('_'):
            continue
        module = importlib.import_module(f'{path.parts[-4]}.management.commands.{path.stem}')
        guarded[path.stem] = issubclass(module.Command, FakeDataCommand)

    assert sorted(guarded) == sorted([*COMMANDS, *OTHER_COMMANDS])
    assert sorted(name for name, is_guarded in guarded.items() if is_guarded) == sorted(COMMANDS)
