"""Keep imports and fixture patches bound to the same runtime module."""
import sys
from consumer_intelligence.app import guided

sys.modules[__name__] = guided
