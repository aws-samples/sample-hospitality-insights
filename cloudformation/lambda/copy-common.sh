#!/bin/bash

# Copy common directory to Lambda functions that need it
# Only functions that READ for DISPLAY purposes need table_resolver

COMMON_DIR="common"
TARGET_DIRS=(
    "dashboard"
    "insights"
)

echo "Copying common directory to Lambda functions that use table_resolver for display..."

for dir in "${TARGET_DIRS[@]}"; do
    if [ -d "$dir" ]; then
        echo "  → $dir/"
        cp -r "$COMMON_DIR" "$dir/"
    else
        echo "  ✗ $dir/ not found"
    fi
done

echo "Done!"
