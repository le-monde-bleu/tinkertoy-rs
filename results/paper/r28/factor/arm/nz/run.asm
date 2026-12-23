     548:	b580      	push	{r7, lr}
     54a:	466f      	mov	r7, sp
     54c:	b0e4      	sub	sp, #400	; 0x190
     54e:	f10d 08e0 	add.w	r8, sp, #224	; 0xe0
     552:	f240 031c 	movw	r3, #28
     556:	f10d 012e 	add.w	r1, sp, #46	; 0x2e
     55a:	f108 0950 	add.w	r9, r8, #80	; 0x50
     55e:	f50d 7ac0 	add.w	sl, sp, #384	; 0x180
     562:	f04f 0b00 	mov.w	fp, #0
     566:	f2c2 0300 	movt	r3, #8192	; 0x2000
     56a:	4642      	mov	r2, r8
     56c:	f04f 0e00 	mov.w	lr, #0
     570:	1c48      	adds	r0, r1, #1
     572:	f8ad b02e 	strh.w	fp, [sp, #46]	; 0x2e
     576:	900a      	str	r0, [sp, #40]	; 0x28
     578:	681d      	ldr	r5, [r3, #0]
     57a:	1c6e      	adds	r6, r5, #1
     57c:	f080 8370 	bcs.w	c60 <iot_image::board::edge::common::run+0x718>
     580:	e853 4f00 	ldrex	r4, [r3]
     584:	42ac      	cmp	r4, r5
     586:	d108      	bne.n	59a <iot_image::board::edge::common::run+0x52>
     588:	e843 6500 	strex	r5, r6, [r3]
     58c:	2d00      	cmp	r5, #0
     58e:	f04f 0500 	mov.w	r5, #0
     592:	bf08      	it	eq
     594:	f04f 35ff 	moveq.w	r5, #4294967295
     598:	e002      	b.n	5a0 <iot_image::board::edge::common::run+0x58>
     59a:	2500      	movs	r5, #0
     59c:	f3bf 8f2f 	clrex
     5a0:	07ed      	lsls	r5, r5, #31
     5a2:	4625      	mov	r5, r4
     5a4:	d0e9      	beq.n	57a <iot_image::board::edge::common::run+0x32>
     5a6:	ae0c      	add	r6, sp, #48	; 0x30
     5a8:	4655      	mov	r5, sl
     5aa:	e8b6 1001 	ldmia.w	r6!, {r0, ip}
     5ae:	e8a5 1001 	stmia.w	r5!, {r0, ip}
     5b2:	8830      	ldrh	r0, [r6, #0]
     5b4:	8028      	strh	r0, [r5, #0]
     5b6:	f8bd 018c 	ldrh.w	r0, [sp, #396]	; 0x18c
     5ba:	f8ad 00d8 	strh.w	r0, [sp, #216]	; 0xd8
     5be:	f89d 018e 	ldrb.w	r0, [sp, #398]	; 0x18e
     5c2:	f88d 00da 	strb.w	r0, [sp, #218]	; 0xda
     5c6:	f102 0030 	add.w	r0, r2, #48	; 0x30
     5ca:	e9c2 1b06 	strd	r1, fp, [r2, #24]
     5ce:	4651      	mov	r1, sl
     5d0:	f8c2 b02c 	str.w	fp, [r2, #44]	; 0x2c
     5d4:	f8c2 b024 	str.w	fp, [r2, #36]	; 0x24
     5d8:	f8c2 b00c 	str.w	fp, [r2, #12]
     5dc:	f8c2 b000 	str.w	fp, [r2]
     5e0:	c960      	ldmia	r1!, {r5, r6}
     5e2:	c060      	stmia	r0!, {r5, r6}
     5e4:	2602      	movs	r6, #2
     5e6:	8809      	ldrh	r1, [r1, #0]
     5e8:	8001      	strh	r1, [r0, #0]
     5ea:	f8bd 00d8 	ldrh.w	r0, [sp, #216]	; 0xd8
     5ee:	990a      	ldr	r1, [sp, #40]	; 0x28
     5f0:	f8a2 0045 	strh.w	r0, [r2, #69]	; 0x45
     5f4:	f89d 00da 	ldrb.w	r0, [sp, #218]	; 0xda
     5f8:	f882 0047 	strb.w	r0, [r2, #71]	; 0x47
     5fc:	ea5f 70ce 	movs.w	r0, lr, lsl #31
     600:	f882 b044 	strb.w	fp, [r2, #68]	; 0x44
     604:	f04f 0e01 	mov.w	lr, #1
     608:	e9c2 4b0f 	strd	r4, fp, [r2, #60]	; 0x3c
     60c:	f882 603a 	strb.w	r6, [r2, #58]	; 0x3a
     610:	f8a2 b04c 	strh.w	fp, [r2, #76]	; 0x4c
     614:	f882 b04a 	strb.w	fp, [r2, #74]	; 0x4a
     618:	f8a2 b048 	strh.w	fp, [r2, #72]	; 0x48
     61c:	464a      	mov	r2, r9
     61e:	d0ab      	beq.n	578 <iot_image::board::edge::common::run+0x30>
     620:	ac0c      	add	r4, sp, #48	; 0x30
     622:	4641      	mov	r1, r8
     624:	22a0      	movs	r2, #160	; 0xa0
     626:	4620      	mov	r0, r4
     628:	f000 fbc3 	bl	db2 <__aeabi_memcpy4>
     62c:	2200      	movs	r2, #0
     62e:	f104 0a48 	add.w	sl, r4, #72	; 0x48
     632:	9205      	str	r2, [sp, #20]
     634:	2202      	movs	r2, #2
     636:	a835      	add	r0, sp, #212	; 0xd4
     638:	f50d 7bc0 	add.w	fp, sp, #384	; 0x180
     63c:	a936      	add	r1, sp, #216	; 0xd8
     63e:	f04f 0900 	mov.w	r9, #0
     642:	920a      	str	r2, [sp, #40]	; 0x28
     644:	2200      	movs	r2, #0
     646:	f8ad 90d0 	strh.w	r9, [sp, #208]	; 0xd0
     64a:	e9cd 9935 	strd	r9, r9, [sp, #212]	; 0xd4
     64e:	f8ad 90dc 	strh.w	r9, [sp, #220]	; 0xdc
     652:	9208      	str	r2, [sp, #32]
     654:	9203      	str	r2, [sp, #12]
     656:	9201      	str	r2, [sp, #4]
     658:	f8cd a01c 	str.w	sl, [sp, #28]
     65c:	eb00 0046 	add.w	r0, r0, r6, lsl #1
     660:	9006      	str	r0, [sp, #24]
     662:	9805      	ldr	r0, [sp, #20]
     664:	f020 0003 	bic.w	r0, r0, #3
     668:	0580      	lsls	r0, r0, #22
     66a:	9002      	str	r0, [sp, #8]
     66c:	9803      	ldr	r0, [sp, #12]
     66e:	3801      	subs	r0, #1
     670:	f000 0003 	and.w	r0, r0, #3
     674:	4408      	add	r0, r1
     676:	9004      	str	r0, [sp, #16]
     678:	9309      	str	r3, [sp, #36]	; 0x24
     67a:	f8cd 90e8 	str.w	r9, [sp, #232]	; 0xe8
     67e:	4659      	mov	r1, fp
     680:	e9cd 9938 	strd	r9, r9, [sp, #224]	; 0xe0
     684:	2003      	movs	r0, #3
     686:	f8cd 8180 	str.w	r8, [sp, #384]	; 0x180
     68a:	df00      	svc	0
     68c:	2800      	cmp	r0, #0
     68e:	d0f4      	beq.n	67a <iot_image::board::edge::common::run+0x132>
     690:	4605      	mov	r5, r0
     692:	f44f 407f 	mov.w	r0, #65280	; 0xff00
     696:	ea00 2015 	and.w	r0, r0, r5, lsr #8
     69a:	b2a9      	uxth	r1, r5
     69c:	ea40 2411 	orr.w	r4, r0, r1, lsr #8
     6a0:	b2ea      	uxtb	r2, r5
     6a2:	ea4f 6c15 	mov.w	ip, r5, lsr #24
     6a6:	2a07      	cmp	r2, #7
     6a8:	f000 80ac 	beq.w	804 <iot_image::board::edge::common::run+0x2bc>
     6ac:	2a08      	cmp	r2, #8
     6ae:	f000 8077 	beq.w	7a0 <iot_image::board::edge::common::run+0x258>
     6b2:	2a09      	cmp	r2, #9
     6b4:	bf08      	it	eq
     6b6:	ebb9 6f15 	cmpeq.w	r9, r5, lsr #24
     6ba:	f040 80de 	bne.w	87a <iot_image::board::edge::common::run+0x332>
     6be:	980a      	ldr	r0, [sp, #40]	; 0x28
     6c0:	b2c0      	uxtb	r0, r0
     6c2:	2802      	cmp	r0, #2
     6c4:	bf1c      	itt	ne
     6c6:	9809      	ldrne	r0, [sp, #36]	; 0x24
     6c8:	f010 0001 	andsne.w	r0, r0, #1
     6cc:	f000 80d5 	beq.w	87a <iot_image::board::edge::common::run+0x332>
     6d0:	9808      	ldr	r0, [sp, #32]
     6d2:	4284      	cmp	r4, r0
     6d4:	f040 80d1 	bne.w	87a <iot_image::board::edge::common::run+0x332>
     6d8:	ab36      	add	r3, sp, #216	; 0xd8
     6da:	2000      	movs	r0, #0
     6dc:	2100      	movs	r1, #0
     6de:	5c5a      	ldrb	r2, [r3, r1]
     6e0:	3101      	adds	r1, #1
     6e2:	2904      	cmp	r1, #4
     6e4:	4410      	add	r0, r2
     6e6:	d1fa      	bne.n	6de <iot_image::board::edge::common::run+0x196>
     6e8:	9905      	ldr	r1, [sp, #20]
     6ea:	f827 0cb2 	strh.w	r0, [r7, #-178]
     6ee:	b280      	uxth	r0, r0
     6f0:	b289      	uxth	r1, r1
     6f2:	4281      	cmp	r1, r0
     6f4:	f040 82b9 	bne.w	c6a <iot_image::board::edge::common::run+0x722>
     6f8:	f8cd 90e8 	str.w	r9, [sp, #232]	; 0xe8
     6fc:	4659      	mov	r1, fp
     6fe:	e9cd 9938 	strd	r9, r9, [sp, #224]	; 0xe0
     702:	200a      	movs	r0, #10
     704:	f8cd 8180 	str.w	r8, [sp, #384]	; 0x180
     708:	df00      	svc	0
     70a:	2800      	cmp	r0, #0
     70c:	f000 82b5 	beq.w	c7a <iot_image::board::edge::common::run+0x732>
     710:	4604      	mov	r4, r0
     712:	f64f 7000 	movw	r0, #65280	; 0xff00
     716:	f2c0 00ff 	movt	r0, #255	; 0xff
     71a:	ae63      	add	r6, sp, #396	; 0x18c
     71c:	4028      	ands	r0, r5
     71e:	9009      	str	r0, [sp, #36]	; 0x24
     720:	f040 002d 	orr.w	r0, r0, #45	; 0x2d
     724:	9038      	str	r0, [sp, #224]	; 0xe0
     726:	2500      	movs	r5, #0
     728:	f8cd 8180 	str.w	r8, [sp, #384]	; 0x180
     72c:	9838      	ldr	r0, [sp, #224]	; 0xe0
     72e:	4659      	mov	r1, fp
     730:	9063      	str	r0, [sp, #396]	; 0x18c
     732:	2004      	movs	r0, #4
     734:	953a      	str	r5, [sp, #232]	; 0xe8
     736:	9039      	str	r0, [sp, #228]	; 0xe4
     738:	9638      	str	r6, [sp, #224]	; 0xe0
     73a:	df00      	svc	0
     73c:	9438      	str	r4, [sp, #224]	; 0xe0
     73e:	2404      	movs	r4, #4
     740:	953a      	str	r5, [sp, #232]	; 0xe8
     742:	4659      	mov	r1, fp
     744:	9838      	ldr	r0, [sp, #224]	; 0xe0
     746:	9063      	str	r0, [sp, #396]	; 0x18c
     748:	2004      	movs	r0, #4
     74a:	e9cd 6438 	strd	r6, r4, [sp, #224]	; 0xe0
     74e:	f8cd 8180 	str.w	r8, [sp, #384]	; 0x180
     752:	df00      	svc	0
     754:	953a      	str	r5, [sp, #232]	; 0xe8
     756:	e9cd 5538 	strd	r5, r5, [sp, #224]	; 0xe0
     75a:	4659      	mov	r1, fp
     75c:	f8cd 8180 	str.w	r8, [sp, #384]	; 0x180
     760:	2007      	movs	r0, #7
     762:	df00      	svc	0
     764:	9038      	str	r0, [sp, #224]	; 0xe0
     766:	953a      	str	r5, [sp, #232]	; 0xe8
     768:	4659      	mov	r1, fp
     76a:	9838      	ldr	r0, [sp, #224]	; 0xe0
     76c:	9063      	str	r0, [sp, #396]	; 0x18c
     76e:	2004      	movs	r0, #4
     770:	e9cd 6438 	strd	r6, r4, [sp, #224]	; 0xe0
     774:	f8cd 8180 	str.w	r8, [sp, #384]	; 0x180
     778:	df00      	svc	0
     77a:	9802      	ldr	r0, [sp, #8]
     77c:	9909      	ldr	r1, [sp, #36]	; 0x24
     77e:	4308      	orrs	r0, r1
     780:	4659      	mov	r1, fp
     782:	f040 002c 	orr.w	r0, r0, #44	; 0x2c
     786:	9038      	str	r0, [sp, #224]	; 0xe0
     788:	953a      	str	r5, [sp, #232]	; 0xe8
     78a:	9838      	ldr	r0, [sp, #224]	; 0xe0
     78c:	9063      	str	r0, [sp, #396]	; 0x18c
     78e:	2000      	movs	r0, #0
     790:	9009      	str	r0, [sp, #36]	; 0x24
     792:	2004      	movs	r0, #4
     794:	e9cd 6438 	strd	r6, r4, [sp, #224]	; 0xe0
     798:	f8cd 8180 	str.w	r8, [sp, #384]	; 0x180
     79c:	df00      	svc	0
     79e:	e76c      	b.n	67a <iot_image::board::edge::common::run+0x132>
     7a0:	980a      	ldr	r0, [sp, #40]	; 0x28
     7a2:	b2c1      	uxtb	r1, r0
     7a4:	2902      	cmp	r1, #2
     7a6:	d068      	beq.n	87a <iot_image::board::edge::common::run+0x332>
     7a8:	9809      	ldr	r0, [sp, #36]	; 0x24
     7aa:	07c0      	lsls	r0, r0, #31
     7ac:	d165      	bne.n	87a <iot_image::board::edge::common::run+0x332>
     7ae:	9808      	ldr	r0, [sp, #32]
     7b0:	4284      	cmp	r4, r0
     7b2:	bf08      	it	eq
     7b4:	4561      	cmpeq	r1, ip
     7b6:	d160      	bne.n	87a <iot_image::board::edge::common::run+0x332>
     7b8:	9a06      	ldr	r2, [sp, #24]
     7ba:	7811      	ldrb	r1, [r2, #0]
     7bc:	7850      	ldrb	r0, [r2, #1]
     7be:	2901      	cmp	r1, #1
     7c0:	f882 9000 	strb.w	r9, [r2]
     7c4:	d104      	bne.n	7d0 <iot_image::board::edge::common::run+0x288>
     7c6:	9904      	ldr	r1, [sp, #16]
     7c8:	7809      	ldrb	r1, [r1, #0]
     7ca:	4288      	cmp	r0, r1
     7cc:	f000 8197 	beq.w	afe <iot_image::board::edge::common::run+0x5b6>
     7d0:	f64f 7000 	movw	r0, #65280	; 0xff00
     7d4:	21ff      	movs	r1, #255	; 0xff
     7d6:	f2c0 00ff 	movt	r0, #255	; 0xff
     7da:	f2c0 7100 	movt	r1, #1792	; 0x700
     7de:	4028      	ands	r0, r5
     7e0:	4408      	add	r0, r1
     7e2:	4659      	mov	r1, fp
     7e4:	f100 7080 	add.w	r0, r0, #16777216	; 0x1000000
     7e8:	9038      	str	r0, [sp, #224]	; 0xe0
     7ea:	f8cd 90e8 	str.w	r9, [sp, #232]	; 0xe8
     7ee:	9838      	ldr	r0, [sp, #224]	; 0xe0
     7f0:	9063      	str	r0, [sp, #396]	; 0x18c
     7f2:	2004      	movs	r0, #4
     7f4:	9039      	str	r0, [sp, #228]	; 0xe4
     7f6:	a863      	add	r0, sp, #396	; 0x18c
     7f8:	9038      	str	r0, [sp, #224]	; 0xe0
     7fa:	2004      	movs	r0, #4
     7fc:	f8cd 8180 	str.w	r8, [sp, #384]	; 0x180
     800:	df00      	svc	0
     802:	e73a      	b.n	67a <iot_image::board::edge::common::run+0x132>
     804:	980a      	ldr	r0, [sp, #40]	; 0x28
     806:	b2c0      	uxtb	r0, r0
     808:	2802      	cmp	r0, #2
     80a:	d136      	bne.n	87a <iot_image::board::edge::common::run+0x332>
     80c:	ab35      	add	r3, sp, #212	; 0xd4
     80e:	21a0      	movs	r1, #160	; 0xa0
     810:	4650      	mov	r0, sl
     812:	b1c1      	cbz	r1, 846 <iot_image::board::edge::common::run+0x2fe>
     814:	f830 2b50 	ldrh.w	r2, [r0], #80
     818:	3950      	subs	r1, #80	; 0x50
     81a:	42a2      	cmp	r2, r4
     81c:	d1f9      	bne.n	812 <iot_image::board::edge::common::run+0x2ca>
     81e:	f810 1c4e 	ldrb.w	r1, [r0, #-78]
     822:	2901      	cmp	r1, #1
     824:	d10f      	bne.n	846 <iot_image::board::edge::common::run+0x2fe>
     826:	f810 ac4d 	ldrb.w	sl, [r0, #-77]
     82a:	f1ba 0f7d 	cmp.w	sl, #125	; 0x7d
     82e:	d80a      	bhi.n	846 <iot_image::board::edge::common::run+0x2fe>
     830:	2600      	movs	r6, #0
     832:	2104      	movs	r1, #4
     834:	f813 2016 	ldrb.w	r2, [r3, r6, lsl #1]
     838:	2a01      	cmp	r2, #1
     83a:	f040 8184 	bne.w	b46 <iot_image::board::edge::common::run+0x5fe>
     83e:	3902      	subs	r1, #2
     840:	f106 0601 	add.w	r6, r6, #1
     844:	d1f6      	bne.n	834 <iot_image::board::edge::common::run+0x2ec>
     846:	f64f 7000 	movw	r0, #65280	; 0xff00
     84a:	21ff      	movs	r1, #255	; 0xff
     84c:	f2c0 00ff 	movt	r0, #255	; 0xff
     850:	f2c0 7100 	movt	r1, #1792	; 0x700
     854:	4028      	ands	r0, r5
     856:	4308      	orrs	r0, r1
     858:	9038      	str	r0, [sp, #224]	; 0xe0
     85a:	f8cd 90e8 	str.w	r9, [sp, #232]	; 0xe8
     85e:	4659      	mov	r1, fp
     860:	9838      	ldr	r0, [sp, #224]	; 0xe0
     862:	9063      	str	r0, [sp, #396]	; 0x18c
     864:	2004      	movs	r0, #4
     866:	9039      	str	r0, [sp, #228]	; 0xe4
     868:	a863      	add	r0, sp, #396	; 0x18c
     86a:	9038      	str	r0, [sp, #224]	; 0xe0
     86c:	2004      	movs	r0, #4
     86e:	f8cd 8180 	str.w	r8, [sp, #384]	; 0x180
     872:	df00      	svc	0
     874:	f8dd a01c 	ldr.w	sl, [sp, #28]
     878:	e6ff      	b.n	67a <iot_image::board::edge::common::run+0x132>
     87a:	2c00      	cmp	r4, #0
     87c:	f000 80fd 	beq.w	a7a <iot_image::board::edge::common::run+0x532>
     880:	2a01      	cmp	r2, #1
     882:	d141      	bne.n	908 <iot_image::board::edge::common::run+0x3c0>
     884:	f8bd 10d0 	ldrh.w	r1, [sp, #208]	; 0xd0
     888:	f64f 70ff 	movw	r0, #65535	; 0xffff
     88c:	22ff      	movs	r2, #255	; 0xff
     88e:	4281      	cmp	r1, r0
     890:	f000 80f4 	beq.w	a7c <iot_image::board::edge::common::run+0x534>
     894:	3101      	adds	r1, #1
     896:	42a1      	cmp	r1, r4
     898:	bf08      	it	eq
     89a:	ebb9 6f55 	cmpeq.w	r9, r5, lsr #25
     89e:	f040 80ed 	bne.w	a7c <iot_image::board::edge::common::run+0x534>
     8a2:	eb0c 008c 	add.w	r0, ip, ip, lsl #2
     8a6:	a90c      	add	r1, sp, #48	; 0x30
     8a8:	eb01 1000 	add.w	r0, r1, r0, lsl #4
     8ac:	f8b0 1048 	ldrh.w	r1, [r0, #72]	; 0x48
     8b0:	2900      	cmp	r1, #0
     8b2:	f040 80e3 	bne.w	a7c <iot_image::board::edge::common::run+0x534>
     8b6:	f890 103a 	ldrb.w	r1, [r0, #58]	; 0x3a
     8ba:	2902      	cmp	r1, #2
     8bc:	bf04      	itt	eq
     8be:	f890 1044 	ldrbeq.w	r1, [r0, #68]	; 0x44
     8c2:	2900      	cmpeq	r1, #0
     8c4:	f040 80da 	bne.w	a7c <iot_image::board::edge::common::run+0x534>
     8c8:	6c01      	ldr	r1, [r0, #64]	; 0x40
     8ca:	3101      	adds	r1, #1
     8cc:	f000 80d6 	beq.w	a7c <iot_image::board::edge::common::run+0x534>
     8d0:	6982      	ldr	r2, [r0, #24]
     8d2:	2601      	movs	r6, #1
     8d4:	6bc3      	ldr	r3, [r0, #60]	; 0x3c
     8d6:	2a00      	cmp	r2, #0
     8d8:	f880 6044 	strb.w	r6, [r0, #68]	; 0x44
     8dc:	6401      	str	r1, [r0, #64]	; 0x40
     8de:	f8c0 9018 	str.w	r9, [r0, #24]
     8e2:	f000 81d1 	beq.w	c88 <iot_image::board::edge::common::run+0x740>
     8e6:	f882 9000 	strb.w	r9, [r2]
     8ea:	e9c0 1300 	strd	r1, r3, [r0]
     8ee:	f880 903a 	strb.w	r9, [r0, #58]	; 0x3a
     8f2:	8706      	strh	r6, [r0, #56]	; 0x38
     8f4:	e9c0 130c 	strd	r1, r3, [r0, #48]	; 0x30
     8f8:	f8a0 904c 	strh.w	r9, [r0, #76]	; 0x4c
     8fc:	f8a0 4048 	strh.w	r4, [r0, #72]	; 0x48
     900:	6082      	str	r2, [r0, #8]
     902:	f8ad 40d0 	strh.w	r4, [sp, #208]	; 0xd0
     906:	e0f7      	b.n	af8 <iot_image::board::edge::common::run+0x5b0>
     908:	23a0      	movs	r3, #160	; 0xa0
     90a:	4651      	mov	r1, sl
     90c:	2b00      	cmp	r3, #0
     90e:	f000 80b4 	beq.w	a7a <iot_image::board::edge::common::run+0x532>
     912:	460e      	mov	r6, r1
     914:	f101 0050 	add.w	r0, r1, #80	; 0x50
     918:	f836 1948 	ldrh.w	r1, [r6], #-72
     91c:	3b50      	subs	r3, #80	; 0x50
     91e:	42a1      	cmp	r1, r4
     920:	4601      	mov	r1, r0
     922:	d1f3      	bne.n	90c <iot_image::board::edge::common::run+0x3c4>
     924:	1e91      	subs	r1, r2, #2
     926:	2904      	cmp	r1, #4
     928:	f200 80a7 	bhi.w	a7a <iot_image::board::edge::common::run+0x532>
     92c:	e8df f001 	tbb	[pc, r1]
     930:	49277103 	.word	0x49277103
     934:	0018      	.short	0x0018
     936:	0e68      	lsrs	r0, r5, #25
     938:	22ff      	movs	r2, #255	; 0xff
     93a:	283e      	cmp	r0, #62	; 0x3e
     93c:	f200 809e 	bhi.w	a7c <iot_image::board::edge::common::run+0x534>
     940:	f896 004c 	ldrb.w	r0, [r6, #76]	; 0x4c
     944:	07c0      	lsls	r0, r0, #31
     946:	f040 8099 	bne.w	a7c <iot_image::board::edge::common::run+0x534>
     94a:	6830      	ldr	r0, [r6, #0]
     94c:	2800      	cmp	r0, #0
     94e:	f000 8095 	beq.w	a7c <iot_image::board::edge::common::run+0x534>
     952:	68b0      	ldr	r0, [r6, #8]
     954:	f880 c000 	strb.w	ip, [r0]
     958:	2001      	movs	r0, #1
     95a:	f886 004c 	strb.w	r0, [r6, #76]	; 0x4c
     95e:	e06c      	b.n	a3a <iot_image::board::edge::common::run+0x4f2>
     960:	f896 003a 	ldrb.w	r0, [r6, #58]	; 0x3a
     964:	2802      	cmp	r0, #2
     966:	f000 8088 	beq.w	a7a <iot_image::board::edge::common::run+0x532>
     96a:	f896 0038 	ldrb.w	r0, [r6, #56]	; 0x38
     96e:	f886 9038 	strb.w	r9, [r6, #56]	; 0x38
     972:	2801      	cmp	r0, #1
     974:	f040 8081 	bne.w	a7a <iot_image::board::edge::common::run+0x532>
     978:	69b0      	ldr	r0, [r6, #24]
     97a:	b9e0      	cbnz	r0, 9b6 <iot_image::board::edge::common::run+0x46e>
     97c:	e05d      	b.n	a3a <iot_image::board::edge::common::run+0x4f2>
     97e:	e9d6 3203 	ldrd	r3, r2, [r6, #12]
     982:	6970      	ldr	r0, [r6, #20]
     984:	2b00      	cmp	r3, #0
     986:	f8c6 900c 	str.w	r9, [r6, #12]
     98a:	d076      	beq.n	a7a <iot_image::board::edge::common::run+0x532>
     98c:	f896 103a 	ldrb.w	r1, [r6, #58]	; 0x3a
     990:	2902      	cmp	r1, #2
     992:	f000 815e 	beq.w	c52 <iot_image::board::edge::common::run+0x70a>
     996:	6b31      	ldr	r1, [r6, #48]	; 0x30
     998:	4299      	cmp	r1, r3
     99a:	f040 815a 	bne.w	c52 <iot_image::board::edge::common::run+0x70a>
     99e:	6b71      	ldr	r1, [r6, #52]	; 0x34
     9a0:	4291      	cmp	r1, r2
     9a2:	bf04      	itt	eq
     9a4:	69b1      	ldreq	r1, [r6, #24]
     9a6:	2900      	cmpeq	r1, #0
     9a8:	f040 8153 	bne.w	c52 <iot_image::board::edge::common::run+0x70a>
     9ac:	61b0      	str	r0, [r6, #24]
     9ae:	f896 0038 	ldrb.w	r0, [r6, #56]	; 0x38
     9b2:	2800      	cmp	r0, #0
     9b4:	d141      	bne.n	a3a <iot_image::board::edge::common::run+0x4f2>
     9b6:	2002      	movs	r0, #2
     9b8:	f886 9044 	strb.w	r9, [r6, #68]	; 0x44
     9bc:	f886 003a 	strb.w	r0, [r6, #58]	; 0x3a
     9c0:	e03b      	b.n	a3a <iot_image::board::edge::common::run+0x4f2>
     9c2:	f896 004c 	ldrb.w	r0, [r6, #76]	; 0x4c
     9c6:	2800      	cmp	r0, #0
     9c8:	d057      	beq.n	a7a <iot_image::board::edge::common::run+0x532>
     9ca:	f896 004d 	ldrb.w	r0, [r6, #77]	; 0x4d
     9ce:	2800      	cmp	r0, #0
     9d0:	d153      	bne.n	a7a <iot_image::board::edge::common::run+0x532>
     9d2:	f896 003a 	ldrb.w	r0, [r6, #58]	; 0x3a
     9d6:	2802      	cmp	r0, #2
     9d8:	d04f      	beq.n	a7a <iot_image::board::edge::common::run+0x532>
     9da:	6af0      	ldr	r0, [r6, #44]	; 0x2c
     9dc:	2801      	cmp	r0, #1
     9de:	f200 8141 	bhi.w	c64 <iot_image::board::edge::common::run+0x71c>
     9e2:	f106 011c 	add.w	r1, r6, #28
     9e6:	f851 2030 	ldr.w	r2, [r1, r0, lsl #3]
     9ea:	2a00      	cmp	r2, #0
     9ec:	bf18      	it	ne
     9ee:	f1c0 0001 	rsbne	r0, r0, #1
     9f2:	f851 2030 	ldr.w	r2, [r1, r0, lsl #3]
     9f6:	2a00      	cmp	r2, #0
     9f8:	d13f      	bne.n	a7a <iot_image::board::edge::common::run+0x532>
     9fa:	eb01 00c0 	add.w	r0, r1, r0, lsl #3
     9fe:	e9d6 230c 	ldrd	r2, r3, [r6, #48]	; 0x30
     a02:	e9c0 2300 	strd	r2, r3, [r0]
     a06:	2001      	movs	r0, #1
     a08:	f886 0039 	strb.w	r0, [r6, #57]	; 0x39
     a0c:	f886 004d 	strb.w	r0, [r6, #77]	; 0x4d
     a10:	e013      	b.n	a3a <iot_image::board::edge::common::run+0x4f2>
     a12:	f896 004c 	ldrb.w	r0, [r6, #76]	; 0x4c
     a16:	b940      	cbnz	r0, a2a <iot_image::board::edge::common::run+0x4e2>
     a18:	f896 003a 	ldrb.w	r0, [r6, #58]	; 0x3a
     a1c:	22ff      	movs	r2, #255	; 0xff
     a1e:	2802      	cmp	r0, #2
     a20:	d02c      	beq.n	a7c <iot_image::board::edge::common::run+0x534>
     a22:	f896 0038 	ldrb.w	r0, [r6, #56]	; 0x38
     a26:	07c0      	lsls	r0, r0, #31
     a28:	d128      	bne.n	a7c <iot_image::board::edge::common::run+0x534>
     a2a:	e896 0007 	ldmia.w	r6, {r0, r1, r2}
     a2e:	f8c6 9000 	str.w	r9, [r6]
     a32:	b310      	cbz	r0, a7a <iot_image::board::edge::common::run+0x532>
     a34:	f106 030c 	add.w	r3, r6, #12
     a38:	c307      	stmia	r3!, {r0, r1, r2}
     a3a:	6af0      	ldr	r0, [r6, #44]	; 0x2c
     a3c:	2801      	cmp	r0, #1
     a3e:	f200 8111 	bhi.w	c64 <iot_image::board::edge::common::run+0x71c>
     a42:	eb06 00c0 	add.w	r0, r6, r0, lsl #3
     a46:	e9d0 2307 	ldrd	r2, r3, [r0, #28]
     a4a:	f8c0 901c 	str.w	r9, [r0, #28]
     a4e:	b36a      	cbz	r2, aac <iot_image::board::edge::common::run+0x564>
     a50:	6af0      	ldr	r0, [r6, #44]	; 0x2c
     a52:	f1c0 0001 	rsb	r0, r0, #1
     a56:	62f0      	str	r0, [r6, #44]	; 0x2c
     a58:	f896 003a 	ldrb.w	r0, [r6, #58]	; 0x3a
     a5c:	2802      	cmp	r0, #2
     a5e:	d046      	beq.n	aee <iot_image::board::edge::common::run+0x5a6>
     a60:	6b71      	ldr	r1, [r6, #52]	; 0x34
     a62:	428b      	cmp	r3, r1
     a64:	bf04      	itt	eq
     a66:	6b31      	ldreq	r1, [r6, #48]	; 0x30
     a68:	428a      	cmpeq	r2, r1
     a6a:	d123      	bne.n	ab4 <iot_image::board::edge::common::run+0x56c>
     a6c:	2001      	movs	r0, #1
     a6e:	f886 003a 	strb.w	r0, [r6, #58]	; 0x3a
     a72:	f896 0038 	ldrb.w	r0, [r6, #56]	; 0x38
     a76:	bb10      	cbnz	r0, abe <iot_image::board::edge::common::run+0x576>
     a78:	e02d      	b.n	ad6 <iot_image::board::edge::common::run+0x58e>
     a7a:	22ff      	movs	r2, #255	; 0xff
     a7c:	f64f 7000 	movw	r0, #65280	; 0xff00
     a80:	b2d1      	uxtb	r1, r2
     a82:	f2c0 00ff 	movt	r0, #255	; 0xff
     a86:	4028      	ands	r0, r5
     a88:	ea40 6005 	orr.w	r0, r0, r5, lsl #24
     a8c:	4308      	orrs	r0, r1
     a8e:	9038      	str	r0, [sp, #224]	; 0xe0
     a90:	f8cd 90e8 	str.w	r9, [sp, #232]	; 0xe8
     a94:	4659      	mov	r1, fp
     a96:	9838      	ldr	r0, [sp, #224]	; 0xe0
     a98:	9063      	str	r0, [sp, #396]	; 0x18c
     a9a:	2004      	movs	r0, #4
     a9c:	9039      	str	r0, [sp, #228]	; 0xe4
     a9e:	a863      	add	r0, sp, #396	; 0x18c
     aa0:	9038      	str	r0, [sp, #224]	; 0xe0
     aa2:	2004      	movs	r0, #4
     aa4:	f8cd 8180 	str.w	r8, [sp, #384]	; 0x180
     aa8:	df00      	svc	0
     aaa:	e5e6      	b.n	67a <iot_image::board::edge::common::run+0x132>
     aac:	f896 003a 	ldrb.w	r0, [r6, #58]	; 0x3a
     ab0:	2802      	cmp	r0, #2
     ab2:	d01c      	beq.n	aee <iot_image::board::edge::common::run+0x5a6>
     ab4:	f896 1038 	ldrb.w	r1, [r6, #56]	; 0x38
     ab8:	b169      	cbz	r1, ad6 <iot_image::board::edge::common::run+0x58e>
     aba:	07c0      	lsls	r0, r0, #31
     abc:	d01c      	beq.n	af8 <iot_image::board::edge::common::run+0x5b0>
     abe:	69b0      	ldr	r0, [r6, #24]
     ac0:	b1d0      	cbz	r0, af8 <iot_image::board::edge::common::run+0x5b0>
     ac2:	2102      	movs	r1, #2
     ac4:	f886 9044 	strb.w	r9, [r6, #68]	; 0x44
     ac8:	f886 103a 	strb.w	r1, [r6, #58]	; 0x3a
     acc:	224b      	movs	r2, #75	; 0x4b
     ace:	7800      	ldrb	r0, [r0, #0]
     ad0:	2301      	movs	r3, #1
     ad2:	214a      	movs	r1, #74	; 0x4a
     ad4:	e005      	b.n	ae2 <iot_image::board::edge::common::run+0x59a>
     ad6:	69b0      	ldr	r0, [r6, #24]
     ad8:	b170      	cbz	r0, af8 <iot_image::board::edge::common::run+0x5b0>
     ada:	2000      	movs	r0, #0
     adc:	2244      	movs	r2, #68	; 0x44
     ade:	2302      	movs	r3, #2
     ae0:	213a      	movs	r1, #58	; 0x3a
     ae2:	5473      	strb	r3, [r6, r1]
     ae4:	54b0      	strb	r0, [r6, r2]
     ae6:	f896 003a 	ldrb.w	r0, [r6, #58]	; 0x3a
     aea:	2802      	cmp	r0, #2
     aec:	d104      	bne.n	af8 <iot_image::board::edge::common::run+0x5b0>
     aee:	f896 004a 	ldrb.w	r0, [r6, #74]	; 0x4a
     af2:	b908      	cbnz	r0, af8 <iot_image::board::edge::common::run+0x5b0>
     af4:	f8a6 9048 	strh.w	r9, [r6, #72]	; 0x48
     af8:	f045 0280 	orr.w	r2, r5, #128	; 0x80
     afc:	e7be      	b.n	a7c <iot_image::board::edge::common::run+0x534>
     afe:	9801      	ldr	r0, [sp, #4]
     b00:	f64f 7100 	movw	r1, #65280	; 0xff00
     b04:	9c0a      	ldr	r4, [sp, #40]	; 0x28
     b06:	f2c0 01ff 	movt	r1, #255	; 0xff
     b0a:	4029      	ands	r1, r5
     b0c:	4060      	eors	r0, r4
     b0e:	07c0      	lsls	r0, r0, #31
     b10:	4620      	mov	r0, r4
     b12:	bf18      	it	ne
     b14:	f040 0002 	orrne.w	r0, r0, #2
     b18:	ea41 6000 	orr.w	r0, r1, r0, lsl #24
     b1c:	4659      	mov	r1, fp
     b1e:	f040 002e 	orr.w	r0, r0, #46	; 0x2e
     b22:	9038      	str	r0, [sp, #224]	; 0xe0
     b24:	f8cd 90e8 	str.w	r9, [sp, #232]	; 0xe8
     b28:	9838      	ldr	r0, [sp, #224]	; 0xe0
     b2a:	9063      	str	r0, [sp, #396]	; 0x18c
     b2c:	2004      	movs	r0, #4
     b2e:	9039      	str	r0, [sp, #228]	; 0xe4
     b30:	a863      	add	r0, sp, #396	; 0x18c
     b32:	9038      	str	r0, [sp, #224]	; 0xe0
     b34:	2004      	movs	r0, #4
     b36:	f8cd 8180 	str.w	r8, [sp, #384]	; 0x180
     b3a:	df00      	svc	0
     b3c:	9401      	str	r4, [sp, #4]
     b3e:	2002      	movs	r0, #2
     b40:	9b09      	ldr	r3, [sp, #36]	; 0x24
     b42:	900a      	str	r0, [sp, #40]	; 0x28
     b44:	e598      	b.n	678 <iot_image::board::edge::common::run+0x130>
     b46:	2101      	movs	r1, #1
     b48:	aa36      	add	r2, sp, #216	; 0xd8
     b4a:	f803 1016 	strb.w	r1, [r3, r6, lsl #1]
     b4e:	f1ba 0f4f 	cmp.w	sl, #79	; 0x4f
     b52:	9903      	ldr	r1, [sp, #12]
     b54:	f800 9c4e 	strb.w	r9, [r0, #-78]
     b58:	f820 9c50 	strh.w	r9, [r0, #-80]
     b5c:	eb03 0046 	add.w	r0, r3, r6, lsl #1
     b60:	f812 c001 	ldrb.w	ip, [r2, r1]
     b64:	f880 a001 	strb.w	sl, [r0, #1]
     b68:	9805      	ldr	r0, [sp, #20]
     b6a:	f802 a001 	strb.w	sl, [r2, r1]
     b6e:	eba0 000c 	sub.w	r0, r0, ip
     b72:	4450      	add	r0, sl
     b74:	9005      	str	r0, [sp, #20]
     b76:	f8ad 00dc 	strh.w	r0, [sp, #220]	; 0xdc
     b7a:	f04f 0000 	mov.w	r0, #0
     b7e:	bf88      	it	hi
     b80:	2001      	movhi	r0, #1
     b82:	9009      	str	r0, [sp, #36]	; 0x24
     b84:	1c48      	adds	r0, r1, #1
     b86:	f1ba 0f4f 	cmp.w	sl, #79	; 0x4f
     b8a:	f000 0003 	and.w	r0, r0, #3
     b8e:	9003      	str	r0, [sp, #12]
     b90:	d931      	bls.n	bf6 <iot_image::board::edge::common::run+0x6ae>
     b92:	f64f 7000 	movw	r0, #65280	; 0xff00
     b96:	e9cd 9939 	strd	r9, r9, [sp, #228]	; 0xe4
     b9a:	f2c0 00ff 	movt	r0, #255	; 0xff
     b9e:	4005      	ands	r5, r0
     ba0:	f045 0009 	orr.w	r0, r5, #9
     ba4:	9038      	str	r0, [sp, #224]	; 0xe0
     ba6:	f8cd 8180 	str.w	r8, [sp, #384]	; 0x180
     baa:	4659      	mov	r1, fp
     bac:	2001      	movs	r0, #1
     bae:	df00      	svc	0
     bb0:	900a      	str	r0, [sp, #40]	; 0x28
     bb2:	ea45 600a 	orr.w	r0, r5, sl, lsl #24
     bb6:	f04f 0a04 	mov.w	sl, #4
     bba:	f040 0029 	orr.w	r0, r0, #41	; 0x29
     bbe:	9038      	str	r0, [sp, #224]	; 0xe0
     bc0:	f8cd 90e8 	str.w	r9, [sp, #232]	; 0xe8
     bc4:	ad63      	add	r5, sp, #396	; 0x18c
     bc6:	9838      	ldr	r0, [sp, #224]	; 0xe0
     bc8:	4659      	mov	r1, fp
     bca:	9063      	str	r0, [sp, #396]	; 0x18c
     bcc:	2004      	movs	r0, #4
     bce:	f8cd a0e4 	str.w	sl, [sp, #228]	; 0xe4
     bd2:	9538      	str	r5, [sp, #224]	; 0xe0
     bd4:	f8cd 8180 	str.w	r8, [sp, #384]	; 0x180
     bd8:	df00      	svc	0
     bda:	980a      	ldr	r0, [sp, #40]	; 0x28
     bdc:	4659      	mov	r1, fp
     bde:	9038      	str	r0, [sp, #224]	; 0xe0
     be0:	f8cd 90e8 	str.w	r9, [sp, #232]	; 0xe8
     be4:	9838      	ldr	r0, [sp, #224]	; 0xe0
     be6:	9063      	str	r0, [sp, #396]	; 0x18c
     be8:	2004      	movs	r0, #4
     bea:	e9cd 5a38 	strd	r5, sl, [sp, #224]	; 0xe0
     bee:	f8cd 8180 	str.w	r8, [sp, #384]	; 0x180
     bf2:	df00      	svc	0
     bf4:	e025      	b.n	c42 <iot_image::board::edge::common::run+0x6fa>
     bf6:	f64f 7000 	movw	r0, #65280	; 0xff00
     bfa:	4659      	mov	r1, fp
     bfc:	f2c0 00ff 	movt	r0, #255	; 0xff
     c00:	4005      	ands	r5, r0
     c02:	ea45 600a 	orr.w	r0, r5, sl, lsl #24
     c06:	f50d 7ac6 	add.w	sl, sp, #396	; 0x18c
     c0a:	f040 0029 	orr.w	r0, r0, #41	; 0x29
     c0e:	9038      	str	r0, [sp, #224]	; 0xe0
     c10:	f8cd 90e8 	str.w	r9, [sp, #232]	; 0xe8
     c14:	9838      	ldr	r0, [sp, #224]	; 0xe0
     c16:	9063      	str	r0, [sp, #396]	; 0x18c
     c18:	2004      	movs	r0, #4
     c1a:	9039      	str	r0, [sp, #228]	; 0xe4
     c1c:	f8cd a0e0 	str.w	sl, [sp, #224]	; 0xe0
     c20:	f8cd 8180 	str.w	r8, [sp, #384]	; 0x180
     c24:	df00      	svc	0
     c26:	f045 002a 	orr.w	r0, r5, #42	; 0x2a
     c2a:	9038      	str	r0, [sp, #224]	; 0xe0
     c2c:	f8cd 90e8 	str.w	r9, [sp, #232]	; 0xe8
     c30:	4659      	mov	r1, fp
     c32:	9838      	ldr	r0, [sp, #224]	; 0xe0
     c34:	9063      	str	r0, [sp, #396]	; 0x18c
     c36:	2004      	movs	r0, #4
     c38:	e9cd a038 	strd	sl, r0, [sp, #224]	; 0xe0
     c3c:	f8cd 8180 	str.w	r8, [sp, #384]	; 0x180
     c40:	df00      	svc	0
     c42:	9b09      	ldr	r3, [sp, #36]	; 0x24
     c44:	a835      	add	r0, sp, #212	; 0xd4
     c46:	930a      	str	r3, [sp, #40]	; 0x28
     c48:	a936      	add	r1, sp, #216	; 0xd8
     c4a:	9408      	str	r4, [sp, #32]
     c4c:	f8dd a01c 	ldr.w	sl, [sp, #28]
     c50:	e504      	b.n	65c <iot_image::board::edge::common::run+0x114>
     c52:	f640 709e 	movw	r0, #3998	; 0xf9e
     c56:	2109      	movs	r1, #9
     c58:	f2c0 0000 	movt	r0, #0
     c5c:	f000 f84f 	bl	cfe <core::option::expect_failed>
     c60:	f000 f844 	bl	cec <core::option::unwrap_failed>
     c64:	2102      	movs	r1, #2
     c66:	f000 f835 	bl	cd4 <core::panicking::panic_bounds_check>
     c6a:	2000      	movs	r0, #0
     c6c:	f1a7 01b2 	sub.w	r1, r7, #178	; 0xb2
     c70:	9038      	str	r0, [sp, #224]	; 0xe0
     c72:	a837      	add	r0, sp, #220	; 0xdc
     c74:	aa38      	add	r2, sp, #224	; 0xe0
     c76:	f7ff fa33 	bl	e0 <core::panicking::assert_failed>
     c7a:	f241 0027 	movw	r0, #4135	; 0x1027
     c7e:	211e      	movs	r1, #30
     c80:	f2c0 0000 	movt	r0, #0
     c84:	f000 f83b 	bl	cfe <core::option::expect_failed>
     c88:	f640 70a7 	movw	r0, #4007	; 0xfa7
     c8c:	211e      	movs	r1, #30
     c8e:	f2c0 0000 	movt	r0, #0
     c92:	f000 f834 	bl	cfe <core::option::expect_failed>
