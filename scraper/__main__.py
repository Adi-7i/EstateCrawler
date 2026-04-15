"""Allow running as: python -m scraper "query"."""
from scraper.cli import main
import sys

sys.exit(main())
