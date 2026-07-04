# -*- coding: utf-8 -*-
"""Pytest conftest for memory_filter — ensures plugin dir is on sys.path."""
import sys
import os

sys.path.insert(0, os.path.dirname(__file__))
