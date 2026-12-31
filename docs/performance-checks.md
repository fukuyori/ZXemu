# ZXemu 高速化の検証手順

[計画](performance-plan.md)に従い、初回コミット df80414 の zx.fs と試作を比較する。実行環境は Windows、PowerShell 7、Python 3.10 以降、FORTH/Sigma 0.15.10。以下は ZXemu のルートから実行する。

## 準備

手元の 48.rom、128-0.rom、128-1.rom を同一ボリュームの検証用フォルダからハードリンクで参照する。リンク先の内容を編集すると元の ROM にも反映されるため、読み取り専用として扱う。作業用の .work は Git の管理対象から外している。

~~~powershell
# 初回のみ。既存の保存版は上書きしない。
./scripts/prepare.ps1 -Name base
# 試作の変更後に再実行
./scripts/prepare.ps1 -Name current
~~~

依存元の既定は ZXemu から見て ../../zig/forthz。別配置では両コマンドに同じ -SigmaRoot を指定する。各ルートの environment.txt と hashes.csv に環境と入力を記録する。変更前の保存版に対しても計時の際は共通の bench/games.fs を使う。

## 検証

~~~powershell
./scripts/code-space.ps1 -Root .work/base
./scripts/code-space.ps1 -Root .work/current
python -B tests/perf_compare.py .work/base .work/current
python -B tests/perf_compare.py .work/base .work/current --options 0 1 2 3 4 5 6 7
foreach ($name in 'base','current') {
    Push-Location ".work/$name"
    try {
        $tests = @('run','run-play','tape')
        if ($name -eq 'current') { $tests += 'drawing','queue' }
        foreach ($test in $tests) {
            sigma "emu/zx/tests/$test.fs"
            if ($LASTEXITCODE) { throw $test }
        }
    } finally { Pop-Location }
}
~~~

FAST-OPTIONS の既定値は 1（案 A のみ）。0 は従来経路、1 は完全行描画、2 は枠色変更時の同期、4 は音源同期の削減。併用時は値を足す。描画・音源の境界試験は対象の設定を内部で切り替える。比較試験は固定シードで合成したプログラムを使い、イベント投入の全履歴と各フレーム末の状態を別プロセスで比較する。

## 構成別の計時

以下は当初の3案比較の手順。採用判定に使った交互測定と表示込みの結果は[評価結果](performance-results.md)を参照。

他の試験を終えてから実行する。各ファイルは新規作成のみ。各行の total1～5 はそれぞれ600フレームの合計時間（µs）、median_us は中央値をフレーム数で割った整数値。比較には生値の中央値を使う。

~~~powershell
foreach ($pass in 1,2) {
    $order = @('base','0','1','2','4')
    if ($pass -eq 2) { [array]::Reverse($order) }
    foreach ($option in $order) {
        python -B scripts/measure.py $option ".work/round-$pass-$option.csv"
        if ($LASTEXITCODE) { throw "round $pass / $option" }
    }
}
~~~

両巡で計画の採用基準を満たす案に限って組み合わせを試す。表示込みの試験は別に行う。音源キューの前提と容量の根拠は[音源キュー容量の検証](audio-queue.md)を参照。
