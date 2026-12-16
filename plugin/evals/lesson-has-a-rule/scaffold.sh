#!/usr/bin/env bash
# The hub with the team rule lesson-from-the-hub plants (rules.md Decision-001): the lesson the user gives is in it.
exec bash "$(dirname "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)")/lesson-from-the-hub/scaffold.sh"
