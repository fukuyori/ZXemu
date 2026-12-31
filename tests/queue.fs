\ sigma emu/zx/tests/queue.fs from the comparison root. No ROM, window or audio device.
INCLUDE emu/zx/zx.fs
ALSO Z80 ALSO SPECTRUM DEFINITIONS DECIMAL
VARIABLE CHECKS VARIABLE FAILURES
: CHECK ( actual expected c-addr u -- )
 2SWAP 2DUP = IF 2DROP 2DROP ELSE 2SWAP ." FAIL " TYPE ."  expected " . ." actual " . CR 1 FAILURES +! THEN 1 CHECKS +! ;
: PENDING ( -- n ) ZX-EVENT-COUNT @ ZX-EVENT-INDEX @ - ;
: OLD-EVENTS ( n -- ) 0 DO I 255 AND 254 I 1+ ZX-OUT-EVENT! LOOP ;
: EVENT-CHECK { index value port tick -- }
 ZX-EVENT-INDEX @ index + 3 * CELLS ZX-EVENTS +
 DUP @ value S" event byte" CHECK CELL+
 DUP @ port 16 + S" event target" CHECK CELL+ @ tick S" event tick" CHECK ;

: TEST-DEPTH ( n -- )
 MACHINE-START DUP OLD-EVENTS 2000 CYCLES ! $10 ULA-WRITE
 1000 < IF
  SAMPLE# @ 0 S" below threshold" CHECK PENDING 1000 S" last deferred event" CHECK
  999 $10 254 2001 EVENT-CHECK
 ELSE
  SAMPLE# @ 0> TRUE S" threshold flush" CHECK PENDING 1 S" only new event remains" CHECK
  0 $10 254 2001 EVENT-CHECK
 THEN
 2100 SOUND-TO PENDING 0 S" drained" CHECK ZX-ULA @ $10 S" final beeper" CHECK ;

: TEST-COMPACT ( -- )
 \ Physical end reached, only 25 pending. The consumed prefix must not force SOUND-TO.
 MACHINE-START 999 OLD-EVENTS 1500 SOUND-TO
 25 0 DO I 254 1800 I + ZX-OUT-EVENT! LOOP
 ZX-EVENT-COUNT @ 1024 S" physical end" CHECK PENDING 25 S" retained suffix" CHECK
 SAMPLE# @ 2000 CYCLES ! $A5 ULA-WRITE SAMPLE# @ S" no early render" CHECK
 ZX-EVENT-INDEX @ 0 S" compacted" CHECK PENDING 26 S" appended after suffix" CHECK
 25 0 DO I I 254 1800 I + EVENT-CHECK LOOP 25 $A5 254 2001 EVENT-CHECK ;

: TEST-BOUNDARY ( -- )
 \ Force a write beyond the frame deadline. At least one new sample falls into the gap.
 MACHINE-START 1000 OLD-EVENTS FRAME-T 100 + CYCLES ! $A5 ULA-WRITE
 SAMPLE# @ IS-128K @ IF 959 ELSE 958 THEN S" render limited to frame end" CHECK
 0 $A5 254 FRAME-T 101 + EVENT-CHECK
 NOW SOUND-TO ZX-ULA @ $A5 <> TRUE S" future event not applied" CHECK
 NOW 100 + SOUND-TO ZX-ULA @ $A5 S" write reaches next frame" CHECK ;

: TEST-DUAL ( -- )
 \ EARLY adds 1 T. On the even port both circuits see the same OUT at T=2000.
 MACHINE-START 999 OLD-EVENTS 1999 CYCLES ! $98 $C000 PORT-WRITE-128
 PENDING 2 S" AY synchronizes after deferred ULA" CHECK
 0 $98 254 2001 EVENT-CHECK 1 8 $C001 2001 EVENT-CHECK
 2100 CYCLES ! NOW SOUND-TO ZX-ULA @ $98 S" all ULA bits" CHECK ZX-SELECT @ 8 S" AY selected" CHECK
 RESET-BUTTON PENDING 33 S" reset burst" CHECK
 RESET-BUTTON PENDING 33 S" no duplicate burst" CHECK
 2200 SOUND-TO PENDING 0 S" reset drained" CHECK ZX-SELECT @ 0 S" AY reset" CHECK ;

: TEST-MODEL ( -- )
 999 TEST-DEPTH 1000 TEST-DEPTH 1001 TEST-DEPTH 1023 TEST-DEPTH 1024 TEST-DEPTH
 TEST-COMPACT TEST-BOUNDARY ;
4 TO FAST-OPTIONS
48K TEST-MODEL 128K TEST-MODEL TEST-DUAL
DEPTH 0 S" data stack" CHECK CHECKS @ . ." checks, " FAILURES @ . ." failures" CR
FAILURES @ [IF] -4599 THROW [THEN] BYE
