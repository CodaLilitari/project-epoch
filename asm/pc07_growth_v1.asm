; Project Epoch. Level-ups for logical PC $07, and her name in battle messages.
; norom, base $4B5000. No new RAM. $4B5800 holds her growth row: four HP
; brackets, four MP brackets, seven stat rates. The numbers are authored in
; assets/source/schala/v0/content/schala_progression_v0.json. The rest of that
; design stays uninstalled.
;
; The retail HP and MP growth tables have seven rows. The eighth stat row
; exists and is all zeros. Schala reads her own row here. The original seven
; continue into the retail routine at C1:F630, which is unchanged.

!hp = $4B5800
!mp = $4B5808
!rate = $4B5810
!level = $0012

    jmp LevelUp
    jmp BattlerName

; HP or MP. Each bracket is a last level and a gain, as in the retail tables.
macro Pool(brackets, field, limit)
    ldx.w #0
?find:
    lda.l <brackets>,x
    cmp.w !level,y
    bcs ?gain
    inx
    inx
    cpx.w #8
    bcc ?find
    bra ?done                   ; past the last bracket, gain nothing
?gain:
    lda.l <brackets>+1,x
    rep #$21
    and.w #$00FF
    adc.w <field>,y
    cmp.w #<limit>
    bcc ?store
    lda.w #<limit>
?store:
    sta.w <field>,y
    sep #$20
?done:
endmacro

; One base stat: her stored baseline plus growth, at most 99. Tabs raise the
; baseline, so they survive a level-up here as they do for the original seven.
macro Stat(column, baseline, live)
    lda.l !rate+<column>
    jsr Share
    clc
    lda.w <baseline>,y
    adc.b $2C
    bcs ?most
    cmp.b #99
    bcc ?store
?most:
    lda.b #99
?store:
    sta.w <live>,y
endmacro

; $C1:F626 runs once per level step. M8, X16, D=0, DBR=$7E. $B28B is zero only
; when C1:F7B9 has just raised the level of the record at $B285.
LevelUp:
    lda.w $B28B
    bne .same
    ldx.w $B285
    lda.w $0000,x
    cmp.b #$07
    beq .own
    jml $C1F630
.same:
    jml $C1F7B8                 ; the retail RTS
.own:
    txy
    %Pool(!hp, $0005, 999)      ; maximum HP
    %Pool(!mp, $0009, 99)       ; maximum MP
    %Stat(0, $002F, $000B)      ; Power
    %Stat(1, $0030, $000C)      ; Stamina
    %Stat(3, $0032, $000F)      ; Hit
    %Stat(4, $0033, $0010)      ; Evade
    %Stat(5, $0034, $000E)      ; Magic
    %Stat(6, $0035, $0011)      ; Magic Defense
    lda.b #50                   ; Speed never grows. Keep the retail limit.
    cmp.w $000D,y
    bcs .done
    sta.w $000D,y
.done:
    jml $C1F7B8

; A8 = growth per hundred levels. $2C = floor(growth * (level - 1) / 100).
; The retail routine uses $28-$2D as scratch at the same point.
Share:
    rep #$20
    and.w #$00FF
    sta.b $28
    stz.b $2C
    lda.w !level,y
    and.w #$00FF
    tax
    lda.w #0
.step:
    dex
    beq .done
    bmi .done                   ; level 0 would be a damaged record
    clc
    adc.b $28
.hundred:
    cmp.w #100
    bcc .step
    sbc.w #100
    inc.b $2C
    bra .hundred
.done:
    sep #$20
    rts

; $C2:5A2E, text code $11. M16, X16, D=$0200, DBR=$7E, X = 2 * character ID.
; The retail name pointer for ID 7 is null. The battle message table at
; $CE:EF11 only passes the ID of someone in the battle, so 7 there is Schala.
; Everything else goes on to the Dream Tech name hook that was here before,
; which also carries the retail path.
BattlerName:
    cpx.w #14
    bne .other
    lda.b $0D
    cmp.w #$EF11
    bne .other
    lda.b $0E
    cmp.w #$CEEF
    bne .other
    lda.w #$5244                ; her name's six tiles at $47:5244
    sta.b $37
    sep #$20
    lda.b #$47
    sta.b $39
    lda.b #1
    sta.b $30
    lda.b #6
    jml $C25A43
.other:
    jml $4B310F
