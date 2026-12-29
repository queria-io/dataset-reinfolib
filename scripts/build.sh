#!/usr/bin/env bash
set -euo pipefail
# trade_prices / land_prices などは area・quarter / タイル単位の増分取得で、
# 取得済みのデータと取得の状態を前回のバージョンの _source から引き継ぐ。
# 共通ビルドは、最新のバージョンから作業場のカタログを作ってから始まる
exec "$(dirname "$0")/../shared/scripts/build-fdl.sh" "$@"
