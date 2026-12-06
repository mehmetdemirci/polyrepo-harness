#!/usr/bin/env bash
exec bash "$(dirname "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)")/scaffold-demo.sh"
