#!/usr/bin/env bash
# Build from a tagged commit rather than copying the working directory.
set -euo pipefail
tag=${1:?Usage: bash scripts/package.sh vMAJOR.MINOR.PATCH output-directory}
[[ "$tag" =~ ^v[0-9]+\.[0-9]+\.[0-9]+$ ]] || exit 2
commit=$(git rev-parse --verify "refs/tags/$tag^{commit}")
git merge-base --is-ancestor "$commit" HEAD
version=${tag#v}
out=${2:?Choose a new output directory}
mkdir "$out"
out=$(cd "$out" && pwd)
scratch=$(mktemp -d)
trap 'rm -rf -- "$scratch"' EXIT
export SOURCE_DATE_EPOCH=$(git show -s --format=%ct "$commit")
git archive --prefix="agent-commons-$version/" --format=zip -o "$out/agent-commons-$version.zip" "$commit"
git archive "$commit" | tar -xf - -C "$scratch"
cd "$scratch"
test "$(python -c 'import tomllib; print(tomllib.load(open("pyproject.toml", "rb"))["project"]["version"])')" = "$version"
mkdir app
cp -R agent_commons LICENSE app/
printf '%s\n' 'from agent_commons.cli import main' 'raise SystemExit(main())' > app/__main__.py
python -m zipapp app --compress -o "$out/agent-commons-$version.pyz"
python -m unittest discover -q
python examples/council.py
python -m build --no-isolation --outdir "$out"
cd "$out"
wheel="agent_commons-$version-py3-none-any.whl"
python -m venv "$scratch/smoke"
"$scratch/smoke/bin/python" -m pip install --no-index --no-deps "$wheel"
"$scratch/smoke/bin/commons" demo
python "agent-commons-$version.pyz" demo
sha256sum "agent-commons-$version.pyz" "agent-commons-$version.zip" "$wheel" "agent_commons-$version.tar.gz" > SHA256SUMS
sha256sum -c SHA256SUMS
