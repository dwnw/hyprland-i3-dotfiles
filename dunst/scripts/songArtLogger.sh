#!/bin/bash
# Album art for Spotify/music notifications; fail safely for other notifications.
TMP_DIR="$HOME/.cache/dunst"
TMP_COVER_PATH="$TMP_DIR/$DUNST_SUMMARY.png"
TMP_TEMP_PATH="$TMP_DIR/temp.png"

mkdir -p "$TMP_DIR"

ART_URL="$(playerctl -p spotify,%any metadata mpris:artUrl 2>/dev/null | head -n1 | sed -e 's/open.spotify.com/i.scdn.co/g')"
if [ -n "$ART_URL" ]; then
    curl -fsS "$ART_URL" --output "$TMP_COVER_PATH" 2>/dev/null || true
fi

# Dunst may provide its own icon as temp.png; use it only if present.
if [ -f "$TMP_TEMP_PATH" ] && [ -n "$DUNST_SUMMARY" ]; then
    cp -f "$TMP_TEMP_PATH" "$TMP_COVER_PATH" 2>/dev/null || true
fi
exit 0
