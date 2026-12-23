# Sourced by demo.tape before the recording starts: a copy of the example project, and `check.py` as a short command.
# The output is the tool's own. Only its lines are fitted to the window: the trace is cut at the edge, the audit is wrapped.
rm -rf /tmp/shop && cp -r examples/shop /tmp/shop
REPO=$PWD
cd /tmp/shop
export PYTHONDONTWRITEBYTECODE=1 PS1='\[\e[1;36m\]$\[\e[0m\] '
mkdir -p /tmp/bin && ln -sf "$(command -v python3)" /tmp/bin/python && export PATH=/tmp/bin:$PATH
check.py() {
  case "$*" in
    *--trace*) python3 "$REPO/tools/check.py" "$@" | cut -c1-99 ;;
    *) python3 "$REPO/tools/check.py" "$@" | fold -s -w 99 ;;
  esac
}
clear
