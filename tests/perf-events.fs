\ Included in an instrumented copy of zx.fs only. Each event is three little-endian cells.
VARIABLE PERF-LOG VARIABLE PERF-COUNT CREATE PERF-TRIPLE 3 CELLS ALLOT
VARIABLE PERF-FAULT 0 PERF-FAULT !
: PERF-OUT { value port tick -- }
 PERF-FAULT @ 1 = IF tick 1+ TO tick 0 PERF-FAULT ! THEN
 value PERF-TRIPLE ! port PERF-TRIPLE CELL+ ! tick PERF-TRIPLE 2 CELLS + !
 PERF-TRIPLE 3 CELLS PERF-LOG @ WRITE-FILE THROW 1 PERF-COUNT +!
 value port tick ZX-OUT-EVENT! ;
