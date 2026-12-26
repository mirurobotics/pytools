import sys

from pytools.commands.root import run
from pytools.services.lint.lint import LintError
from pytools.services.pytestcov.pytestcov import CoverageError


def main() -> int:
    """Run the pytools command line."""
    try:
        run(sys.argv[1:])
    except (CoverageError, LintError) as err:
        sys.stderr.write(f"{err}\n")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
