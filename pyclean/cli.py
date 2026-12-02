# SPDX-FileCopyrightText: 2019 Peter Bittner <django@bittner.it>
#
# SPDX-License-Identifier: GPL-3.0-or-later

"""Command line interface implementation for pyclean."""

import argparse
import logging
import shutil
import sys

from . import __version__
from . import main as main_module

log = logging.getLogger(__name__)


def _normalize_debris_argv(argv, debris_choices):
    """
    Prevent greedy ``-d/--debris`` (``nargs='*'``) from swallowing positional
    ``directory`` arguments such as ``pyclean -d all ./`` or ``pyclean -d ./``.
    """
    choice_set = set(debris_choices)
    value_flags = {'-e', '--erase', '-i', '--ignore'}
    result = []
    deferred_bare_debris = []
    has_positional = False
    i = 0
    n = len(argv)

    while i < n:
        token = argv[i]
        if token == '--':
            result.extend(argv[i:])
            break
        if token in ('-d', '--debris'):
            j = i + 1
            topics = []
            while j < n and argv[j] in choice_set:
                topics.append(argv[j])
                j += 1
            has_following_non_flag = j < n and not argv[j].startswith('-')
            if has_following_non_flag and ('all' in topics or not has_positional):
                if topics:
                    result.extend(f'{token}={topic}' for topic in topics)
                else:
                    deferred_bare_debris.append(token)
            else:
                result.append(token)
                result.extend(topics)
            i = j
            continue
        if token in value_flags:
            result.append(token)
            i += 1
            while i < n and not argv[i].startswith('-'):
                result.append(argv[i])
                i += 1
            continue
        if not token.startswith('-'):
            has_positional = True
        result.append(token)
        i += 1

    result.extend(deferred_bare_debris)
    return result


def parse_arguments():
    """
    Parse and handle CLI arguments.
    """
    debris_default_topics = ['cache', 'coverage', 'package', 'pytest', 'ruff']
    debris_optional_topics = ['complexipy', 'jupyter', 'mypy', 'pyright', 'tox']
    debris_choices = ['all', *debris_default_topics, *debris_optional_topics]
    ignore_default_items = [
        '.direnv',
        '.git',
        '.hg',
        '.svn',
        '.tox',
        '.venv',
        'node_modules',
        'venv',
    ]

    parser = argparse.ArgumentParser(
        description=(
            'Remove bytecode files, cache directories, build and test artifacts '
            'and other debris in your Python project or elsewhere.'
        ),
        epilog='Made with ♥ by Painless Software, 🄯 Peter Bittner.',
    )

    parser.add_argument('--version', action='version', version=__version__)
    parser.add_argument(
        'directory',
        nargs='+',
        help='directory tree to traverse for bytecode and debris',
    )
    parser.add_argument(
        '-d',
        '--debris',
        metavar='TOPIC',
        action='extend',
        nargs='*',
        default=argparse.SUPPRESS,
        choices=debris_choices,
        help='remove leftovers from popular Python development tools'
        ' (may be specified multiple times; optional: all %s; default: %s)'
        % (
            ' '.join(debris_optional_topics),
            ' '.join(debris_default_topics),
        ),
    )
    parser.add_argument(
        '-e',
        '--erase',
        metavar='PATTERN',
        action='extend',
        nargs='+',
        default=[],
        help='delete files or folders matching a globbing pattern (may be specified'
        ' multiple times); this will be interactive unless --yes is used.',
    )
    parser.add_argument(
        '-f',
        '--folders',
        action='store_true',
        help='remove empty directories',
    )
    parser.add_argument(
        '-g',
        '--git-clean',
        action='store_true',
        default=False,
        help='run git clean to remove untracked files; this will be interactive'
        ' unless --yes is used.',
    )
    parser.add_argument(
        '-i',
        '--ignore',
        metavar='DIRECTORY',
        action='extend',
        nargs='+',
        default=None,
        help='directory that should be ignored (may be specified multiple times;'
        ' default: %s)' % ' '.join(ignore_default_items),
    )
    parser.add_argument(
        '-n',
        '--dry-run',
        action='store_true',
        help='show what would be done',
    )

    verbosity = parser.add_mutually_exclusive_group()
    verbosity.add_argument('-q', '--quiet', action='store_true', help='be quiet')
    verbosity.add_argument(
        '-v',
        '--verbose',
        action='store_true',
        help='be more verbose',
    )

    parser.add_argument(
        '-y',
        '--yes',
        action='store_true',
        help='assume yes as answer for interactive questions',
    )

    args = parser.parse_args(_normalize_debris_argv(sys.argv[1:], debris_choices))
    init_logging(args)

    if args.git_clean and not shutil.which('git'):
        parser.error('Git is not available. Install Git to use --git-clean.')

    if args.yes and not args.erase and not args.git_clean:
        parser.error('Specifying --yes only makes sense with --erase or --git-clean.')

    if 'debris' in args:
        if 'all' in args.debris:
            args.debris = debris_default_topics + debris_optional_topics
        elif not args.debris:
            args.debris = debris_default_topics
        log.debug('Debris topics to scan for: %s', ' '.join(args.debris))
    else:
        args.debris = []

    args.explicit_ignore = args.ignore if args.ignore is not None else []
    # Keep defaults first while deduplicating explicit repeats.
    args.ignore = list(dict.fromkeys([*ignore_default_items, *args.explicit_ignore]))

    log.debug('Ignored directories: %s', ' '.join(args.ignore))

    return args


def init_logging(args):
    """
    Set the log level according to the -v/-q command line options.
    """
    log_level = (
        logging.FATAL if args.quiet else logging.DEBUG if args.verbose else logging.INFO
    )
    log_format = '%(message)s'
    logging.basicConfig(level=log_level, format=log_format)


def main():
    """
    Entry point for CLI application.
    """
    args = parse_arguments()

    try:
        main_module.pyclean(args)
    except Exception as err:
        raise SystemExit(err)
    except KeyboardInterrupt:
        msg = 'Aborted by user.'
        raise SystemExit(msg)
