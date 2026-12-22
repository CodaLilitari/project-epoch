; Project Epoch. Party-wide healing for logical PC $07.
; norom, base $4B5900. No new RAM.
;
; Event commands $F8-$FA restore the party through two retail loops, at $C2:8D05 for HP
; and $C2:8D45 for MP. Both walk the seven original records and stop at $2830, where
; Schala's record starts. The last four bytes of each loop (lda #$0000, rts) now jump here.
; When $2830 holds character 7, her record gets the same treatment. Otherwise nothing
; changes. A, X and Y are 16-bit on entry and the data bank is $7E.

    jmp HealHp
    jmp HealMp

HealHp:
    jsr Live
    bne Done
    ; Current HP = base maximum plus the accessory's bonus, by the retail routine for record Y.
    ; It ends in rts, so it returns to an rtl in bank $C2, and that returns to .back.
    phk
    pea.w .back-1
    pea.w $8009-1
    jml $C28D1C
.back:
    bra Done

HealMp:
    jsr Live
    bne Done
    sep #$20
    lda.w $0009,y
    sta.w $0007,y
    rep #$20

Done:
    lda.w #$0000
    jml $C28D44                 ; an rts in bank $C2

; Z is set when $2830 holds character 7. Y points at her record.
Live:
    ldy.w #$2830
    lda.w $0000,y
    and.w #$00FF
    cmp.w #$0007
    rts
