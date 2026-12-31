#!/bin/sh
# The exception that Ubuntu 24.04 and later need for the sandbox, for CI and for
# a checkout. Asks for the administrator. What it does: desktop/ubuntu-sandbox.sh
exec sudo sh "$(dirname "$0")/../desktop/ubuntu-sandbox.sh"
