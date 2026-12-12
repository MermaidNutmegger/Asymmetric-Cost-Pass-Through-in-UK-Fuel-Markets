"""Reusable code for the Rockets & Feathers project."""

import warnings

from pandas.errors import ChainedAssignmentError

warnings.filterwarnings("error", category=ChainedAssignmentError)
