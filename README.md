# racecar-neo-jp（Zenn 原稿リポジトリ）

- `books/racecar-neo-jp/` … 本の設定（config.yaml）と各章の原稿
- `images/racecar-neo-jp/<章番号>/` … 各章の図（PNG）
- `figsrc/` … 図の元データ（SVG と matplotlib スクリプト）。図を直すときはここを編集して PNG を書き出し直す

## プレビュー

    npm install
    npx zenn preview

ブラウザで http://localhost:8000 を開く。

## 公開前にやること

- カバー画像は `books/racecar-neo-jp/cover.png`（作り直すときは `python3 figsrc/cover.py`）
- 題名・カバーに MIT や BWSI の名前を入れない（MIT の名前の使用ルール）。本文では「BWSI で使われている RACECAR Neo のプログラムをもとにした」と書き、関係がないことを明記する
- `config.yaml` の `published: false` を `true` にする
