; Project Epoch. Schala on the menu pages built for seven characters.
; norom, base $4B5A00. No new RAM.
;
; The menus keep one small sprite per character in slots of $40 bytes at $1800. Slot 7 is a
; spare that shows a caster. Character 7 landed on it with nothing loaded, and animating that
; crashed the game. She now uses the ninth slot, $1A00, which the game animates but never
; fills. Its tiles go to VRAM $5000. All eight sprite palettes are taken, so she borrows the
; colours of someone who cannot be on screen with her, and gives them back before that
; character is drawn.
;
; Unless noted, the data bank is $7E and the direct page is 0, as on every menu page.

!slot = $1A00
!names = $0D5F                  ; the party in menu order, $FF at the end

    jmp Name                    ; $C2:887C  jsl
    jmp Letter                  ; $C2:F062  jml
    jmp Slot                    ; $C2:F63C  jsl
    jmp Colours                 ; $C2:F5E2  jsl
    jmp Hide                    ; $C2:F56A  jsl
    jmp EmptyAll                ; $C2:F58A  jsl
    jmp EmptySeven              ; $C2:CE2C  jsl
    jmp Animate                 ; $C2:C9A5  jsl
    jmp Caster                  ; $C2:B9F5  jml
    jmp Swap                    ; $C2:C6D5  jml
    jmp Shop                    ; $C2:DBE9  jsl
    jmp Cost                    ; $4B:0A18  jmp, from the Tech page's jump table

; Calls a routine in bank $C2 that ends in rts. It returns to the rtl at $C2:800D.
macro C2(target)
    phk
    per ?back-1
    pea.w $800C
    jml <target>
?back:
endmacro

; --- Her name ---------------------------------------------------------------------------

; The menu's copy of a character ends with the six name bytes at $9AE0. Name slot 7 belongs
; to the Epoch, so hers comes from the fixed name. A, X and Y are 16-bit.
Name:
    lda.w $9A90
    and.w #$00FF
    cmp.w #$0007
    bne .other
    ldx.w #$14A0
    lda.w #$0005
    mvn $7E,$4A
    inc
    rtl
.other:
    lda.w #$0005
    jml $4701C3                 ; the exchange page's hook, then the retail copy

; Text code 5 prints five letters of a name. When it printed hers, the sixth goes in the next
; cell, in place of the blank that follows. The data bank is the text's.
Letter:
    ply
    pla
    sta.b $87
    lda.w $0000,y
    cmp.w #$9AE0
    bne .done
    lda.l $7E9A90
    and.w #$00FF
    cmp.w #$0007
    bne .done
    sep #$20
    lda.l $7E9AE5
    beq .short
    lda.w $0002,y
    cmp.b #$EF
    beq .blank
    cmp.b #$FF
    bne .print
.blank:
    iny
.print:
    lda.l $7E9AE5
    sta.l $7E0000,x
    lda.b $7E
    sta.l $7E0001,x
    inx
    inx
.short:
    rep #$20
.done:
    jml $C2F00E                 ; iny, iny, rts

; --- Her small sprite -------------------------------------------------------------------

; The end of the routine that turns a character into a slot. A holds the number times $40.
Slot:
    cmp.w #$01C0
    beq .schala
    sta.w $0D2C
    tay
    lsr                         ; are these the colours she borrowed?
    lsr
    lsr
    lsr
    lsr
    inc
    inc
    phx
    pha
    lda.w !slot+$1A
    and.w #$000E
    cmp $01,s
    bne .keep
    phy
    jsr GiveBack
    ply
.keep:
    pla
    plx
    rtl
.schala:
    phx
    jsr Borrow
    plx
    lda.w #!slot-$1800
    sta.w $0D2C
    tay
    rtl

; The attribute bits of her slot name the row she uses: the owner's number plus one, times two.
; Clear them, and load the owner's colours the way retail does. Y is the owner's slot.
GiveBack:
    lda.w !slot+$19
    and.w #$F1FF
    sta.w !slot+$19
    tya
    asl
    asl
    xba
    and.w #$00FF                ; the owner's number
    pha
    asl
    adc.l $E4FFE8
    tax
    lda.l $E40000,x
    tax
    ply
    tya
; X is twelve colours in bank $E4, A the row and Y the character whose weapon adds the rest.
Load:
    phy
    asl
    asl
    asl
    asl
    asl
    adc.w #$95A2
    tay
    lda.w #$0017
    mvn $7E,$E4
    lda.w $041B                 ; the next routine leaves a weapon number here
    pha
    lda $03,s
    %C2($C2F5ED)
    mvn $7E,$D1
    pla
    sta.w $041B
    pla
    sep #$20
    inc.w $0D15                 ; send the palettes
    rep #$20
    rts

; She takes a row of colours, and loads her tiles if her slot does not show her yet.
Borrow:
    jsr Pick
    pha
    ldx.w #$0C00
    ldy.w #$0007
    jsr Load
    pla
    inc
    asl
    xba
    ora.w #$2100                ; tile $100
    sta.w !slot+$19
    lda.w !slot
    and.w #$00FF
    cmp.w #$0007
    beq .ready
    phd
    lda.w #!slot
    tcd
    jsr Graphics
    pld
    sep #$20
    lda.w $0D75                 ; how many slots may load a new frame at once. The Tech page
    bne .loads                  ; says none, because the seven were loaded with the menu.
    inc.w $0D75
.loads:
    rep #$20
.ready:
    rts

; Whose colours? First choice is a character who has not joined. With all eight, the one at
; the far end of the list is never drawn beside her: a page shows three neighbours at a time,
; and only the three active members can cast from the menu.
Pick:
    sep #$30
    ldy.b #$06
.who:
    tya
    ldx.b #$08
.scan:
    cmp.w !names,x
    beq .joined
    dex
    bpl .scan
    bra .found
.joined:
    dey
    bpl .who
    lda.b #$07
    ldx.b #$03
.half:
    cmp.w !names+4,x
    beq .late
    dex
    bpl .half
    ldy.w !names+7
    bra .found
.late:
    ldy.w !names
.found:
    rep #$30
    tya
    rts

; Her tiles, frames, animations and durations, for the slot in the direct page.
Graphics:
    stz.b $04
    lda.w #$1000
    sta.b $07
    lda.w #$4000
    sta.b $0A
    lda.w #$5100
    sta.b $0C
    lda.w #$0404
    sta.b $14
    sep #$20
    lda.b #$42
    sta.b $06
    sta.b $09
    sta.b $1D
    sta.b $20
    lda.b #$07
    sta.b $00
    stz.b $01
    lda.b #$01
    sta.b $02
    sta.b $17
    stz.b $11
    lda.b #$FF
    sta.b $03
    sta.b $12
    rep #$20
    rts

; Retail just rebuilt the seven rows, one per pass. After the last, hers goes back.
Colours:
    inc.b $00
    lda.b $00
    cmp.w #$0007
    bcc .more
    lda.w !slot
    and.w #$00FF
    cmp.w #$0007
    bne .last
    lda.w !slot+$1A
    and.w #$000E
    beq .last
    lsr
    dec
    ldx.w #$0C00
    ldy.w #$0007
    jsr Load
.last:
    lda.w #$0007
.more:
    rtl

; Three retail routines hide or empty slots 0-6 or 0-7. Hers follows. Each hook replaces a
; pea and a pld.
Hide:
    jsr Erase
    lda.b #$40
    sta.w !slot+$18
    stz.w !slot+$11
    pea.w $1980
    pld
    rtl
EmptyAll:
    jsr Empty
    pea.w $19C0
    pld
    rtl
EmptySeven:
    jsr Empty
    pea.w $1980
    pld
    rtl
Empty:
    php
    sep #$20
    jsr Erase
    lda.b #$FF
    sta.w !slot
    stz.w !slot+$11
    stz.w !slot+$18
    plp
    rts
; Retail clears the sprites of slots 0-7 on every frame. The naming page keeps its arrows in the
; next four, so hers are cleared only when she had been drawn.
Erase:
    lda.w !slot
    cmp.b #$07
    bne .done
    lda.b #$E0
    sta.w $0881
    sta.w $0885
    sta.w $0889
    sta.w $088D
    lda.b #$AA
    sta.w $0918
.done:
    rts

; The menu's Exchange page starts an animation. A holds the character times $40, Y the animation.
Animate:
    cmp.w #$01C0
    bne .slot
    lda.w #!slot-$1800
.slot:
    tax
    sep #$20
    tya
    rtl

; Someone's Tech list opens, with their sprite at the top left. A is 8-bit.
Caster:
    stz.w $19D1
    stz.w $19C1
    lda.w $9A90
    cmp.b #$07
    beq .schala
    jml $C2B9FB
.schala:
    rep #$20
    jsr Borrow
    sep #$20
    lda.b #$40
    sta.w !slot+$18
    lda.w !slot+$1A
    and.b #$FE
    sta.w $19DA
    ldx.w #$1C38
    stx.w $19CE
    stz.w $19D8
    lda.w $19C0
    cmp.b #$07
    beq .ready
    rep #$20
    phd
    lda.w #$19C0
    tcd
    jsr Graphics
    pld
    sep #$20
.ready:
    jml $C2BA07                 ; plp, rts

; --- Rules ------------------------------------------------------------------------------

; The Exchange page inside the menu reorders the three active members. The save code only
; accepts Crono first, Marle second and Schala third or in reserve, and quietly writes nothing
; otherwise. The full exchange page already keeps to that. This one now does too. A is 8-bit.
Swap:
    lda.w $0F0D                 ; the second pick, as retail does
    sta.w $0F01
    php
    rep #$30
    pha
    phx
    phy
    sep #$30
    lda.w $0A00
    cmp.b #$05
    beq .allow
    lda.w $0F00
    cmp.w $0F01
    beq .allow
    lda.b #$07
    ldx.b #$08
.scan:
    cmp.w $2980,x
    beq .refuse
    dex
    bpl .scan
.allow:
    rep #$30
    ply
    plx
    pla
    plp
    jml $47038A
.refuse:
    rep #$30
    ply
    plx
    pla
    plp
    %C2($C2EACC)                ; the "no" sound
    jml $C2C6E1

; A shop shows the party in seven columns, and its list has no room for an eighth name and the
; end mark, so with everyone joined it never opened. Schala stays out of it for now. No shop
; sells anything she can wear.
Shop:
    sep #$30
    ldx.b #$00
.scan:
    lda.w !names,x
    cmp.b #$07
    beq .out
    inx
    cpx.b #$08
    bcc .scan
    bra .done
.out:
    cpx.b $73
    bcs .reserve
    dec.b $73
.reserve:
    dec.b $75
    dec.b $85
.shift:
    lda.w !names+1,x
    sta.w !names,x
    lda.w $0D69,x
    sta.w $0D68,x
    inx
    cpx.b #$08
    bcc .shift
.done:
    ldx.b #$00
    rtl

; What a Tech costs. X is its number. The Dual and Triple lists ask with a 16-bit A. The first
; version of this routine expected 8 bits, so opening either list crashed the game for everyone.
Cost:
    php
    sep #$20
    txa
    cmp.b #$80
    bcc .retail
    cmp.b #$88
    bcs .retail
    plp
    lda.l $4B2110,x             ; her Dream Techs
    rtl
.retail:
    plp
    lda.l $CC253B,x
    rtl
