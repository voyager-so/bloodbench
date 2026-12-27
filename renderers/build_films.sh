#!/bin/bash
# build_films.sh BLOODSHOT scene ... : compile the generated films, printing the time of each
set -eo pipefail
cd "$1"; shift
export BLOOD_CACHE_DIR="$HOME/blood-cache"
for s in "$@"; do
  t=$(python3 -c 'import time; print(time.time())')
  ./scripts/bloodshot build "src/examples/studies/bb_$s.blood" | tail -1
  python3 -c "import time; print('film bb_$s built in', round(time.time() - $t, 2), 's')"
done
