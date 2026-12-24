"""Fake data belongs to development: its commands run nowhere else.

They run only where the environment says, in words, that it is a development or
test one. Staging is a published site too, so it refuses as well. To act on such a
database on purpose, the caller says so on the command line with
``--allow-production``.

The rule lives in code and not in a runbook: a guard that only an external
convention knows protects nobody who types the command by hand.
"""

import os

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

ALLOW_FLAG = '--allow-production'
DISPOSABLE = ('development', 'test')


def declared_environment() -> str:
    """What DJANGO_ENV says (variable or backend/.env), or '' when nothing says it.

    Not ``settings.DJANGO_ENV``, which falls back to development: a server that lost
    the variable would pass for a developer machine.
    """
    return os.environ.get('DJANGO_ENV', '').strip()


class FakeDataCommand(BaseCommand):
    """Base of every command that creates, replaces, deletes or uses fake data.

    The check sits in ``execute``, before ``handle`` touches the database, so it
    covers the console and ``call_command`` alike.
    """

    def create_parser(self, prog_name, subcommand, **kwargs):
        parser = super().create_parser(prog_name, subcommand, **kwargs)
        parser.add_argument(
            ALLOW_FLAG, action='store_true',
            help='Run even though this environment does not say it is development. Only to act on it on purpose.',
        )
        return parser

    def execute(self, *args, **options):
        environment = declared_environment()
        if environment not in DISPOSABLE and not options.get('allow_production'):
            said = f'DJANGO_ENV is {environment!r}, not development' if environment else 'DJANGO_ENV is not declared'
            raise CommandError(
                f'{self.__module__.rpartition(".")[2]} refuses to run: {said}, and the database is '
                f'{str(settings.DATABASES["default"]["NAME"])!r}. Declare DJANGO_ENV=development and point the '
                f'database at a copy of your own, or pass {ALLOW_FLAG} to act on this one on purpose.'
            )
        return super().execute(*args, **options)
