#!/usr/bin/env bash
# JR pilot 5: classes 1 to 5 on 6L, then on 8L (never together), each under heavy-guard via run-branch.sh.
cd /home/user/wt-a
W=scripts/stack/studies/jr_pilot5/wrappers
bash $W/run-branch.sh 6l .circuit-cache/jr-pilot5-6l 5 1
bash $W/run-branch.sh 8l .circuit-cache/jr-pilot5-8l 5 1
