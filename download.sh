#!/usr/bin/env bash
#
# download - Download a URL into a date-named file in flyers/
# Usage: ./download.sh URL

set -euo pipefail

# Function to detect MIME type and return appropriate extension
get_file_extension() {
  local file_path="$1"
  local mime_type=$(file --mime-type -b "$file_path")
  local extension=""
  
  case "$mime_type" in
    text/html)                extension=".html" ;;
    application/json)         extension=".json" ;;
    text/plain)               extension=".txt" ;;
    application/javascript)   extension=".js" ;;
    application/xml|text/xml) extension=".xml" ;;
    application/pdf)          extension=".pdf" ;;
    image/jpeg)               extension=".jpg" ;;
    image/png)                extension=".png" ;;
    image/gif)                extension=".gif" ;;
    image/svg+xml)            extension=".svg" ;;
    application/zip)          extension=".zip" ;;
    application/gzip)         extension=".gz" ;;
    application/x-tar)        extension=".tar" ;;
    application/x-bzip2)      extension=".bz2" ;;
    *)                        extension=".html" ;; # Default to HTML if unknown
  esac
  
  echo "$extension"
}

# Check if URL provided
if [ $# -ne 1 ]; then
  echo "Usage: $0 URL"
  exit 1
fi

URL="$1"

# Validate URL format (must start with http:// or https://)
if [[ ! "$URL" =~ ^https?:// ]]; then
  echo "Error: URL must start with http:// or https://"
  exit 1
fi

# Create temporary file and clean it up if the script exits early.
TEMP_FILE=$(mktemp)
trap 'rm -f "$TEMP_FILE"' EXIT

# Download the file
echo "Downloading $URL"
curl -s -L "$URL" -o "$TEMP_FILE" || {
  echo "Error: Failed to download $URL"
  rm -f "$TEMP_FILE"
  exit 1
}

# Get file extension based on MIME type
EXTENSION=$(get_file_extension "$TEMP_FILE")

# Store one snapshot per UTC date, using the date as the filename.
DATE=$(date -u +%F)
OUTPUT_DIR="$(pwd)/flyers"
mkdir -p "$OUTPUT_DIR"
FULL_PATH="${OUTPUT_DIR}/${DATE}${EXTENSION}"

# Don't replace a snapshot if this scraper runs more than once in a day.
if [[ -e "$FULL_PATH" ]]; then
  echo "Snapshot already exists for ${DATE}; keeping $FULL_PATH"
  exit 0
fi

# Keep the archive focused on distinct PDF revisions, not daily copies of the
# same document. Date-named PDFs sort chronologically, so the last match is the
# most recently saved snapshot.
if [[ "$EXTENSION" = ".pdf" ]]; then
  LATEST_PDF=$(find "$OUTPUT_DIR" -maxdepth 1 -type f -name '????-??-??.pdf' -print | sort | tail -n 1)
  if [[ -n "$LATEST_PDF" ]] && cmp -s "$TEMP_FILE" "$LATEST_PDF"; then
    echo "PDF is unchanged from $LATEST_PDF; skipping save"
    exit 0
  fi
fi

# Pretty-print JSON if applicable
if [ "$EXTENSION" = ".json" ]; then
  # Create another temporary file for the pretty-printed version
  PRETTY_TEMP=$(mktemp)
  # Try to pretty-print with jq, but don't fail if jq fails
  if command -v jq &> /dev/null; then
    if jq . "$TEMP_FILE" > "$PRETTY_TEMP" 2>/dev/null; then
      mv "$PRETTY_TEMP" "$TEMP_FILE"
    else
      rm -f "$PRETTY_TEMP"
    fi
  else
    rm -f "$PRETTY_TEMP"
  fi
fi

# Move to final destination and clear the trap's reference to the temp file.
mv "$TEMP_FILE" "$FULL_PATH"
trap - EXIT
echo "Saved $FULL_PATH"
