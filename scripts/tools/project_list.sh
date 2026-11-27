#!/bin/bash

REPO_DIR="/home/martin/src/games/terra-invicta"
FILE_OUTPUT="${REPO_DIR}/scripts/ai/full-projectlist.txt"

# Get fixed game original project list and sort it by tech category and research cost
cat "${REPO_DIR}/Game-ModsDir/TIProjectTemplate.json" | yq -r '.[] | .techCategory + "|" + .dataName + " - " + (.researchCost|tostring)' | sort > $FILE_OUTPUT

# Append custom projects to same list
cat "${REPO_DIR}/Mods/TIProjectTemplate.json" | yq -r '.[] | .techCategory + "|" + .dataName + " - " + (.researchCost|tostring)' | sort >> $FILE_OUTPUT