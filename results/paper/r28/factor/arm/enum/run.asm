     548:	b580      	push	{r7, lr}
     54a:	466f      	mov	r7, sp
     54c:	b0e6      	sub	sp, #408	; 0x198
     54e:	2000      	movs	r0, #0
     550:	f10d 0822 	add.w	r8, sp, #34	; 0x22
     554:	f8ad 0022 	strh.w	r0, [sp, #34]	; 0x22
     558:	f108 0001 	add.w	r0, r8, #1
     55c:	f10d 0ad0 	add.w	sl, sp, #208	; 0xd0
     560:	f240 041c 	movw	r4, #28
     564:	9006      	str	r0, [sp, #24]
     566:	a809      	add	r0, sp, #36	; 0x24
     568:	3003      	adds	r0, #3
     56a:	f2c2 0400 	movt	r4, #8192	; 0x2000
     56e:	46d3      	mov	fp, sl
     570:	2200      	movs	r2, #0
     572:	9005      	str	r0, [sp, #20]
     574:	f10a 0050 	add.w	r0, sl, #80	; 0x50
     578:	9004      	str	r0, [sp, #16]
     57a:	6820      	ldr	r0, [r4, #0]
     57c:	1c41      	adds	r1, r0, #1
     57e:	f080 8387 	bcs.w	c90 <iot_image::board::edge::common::run+0x748>
     582:	e854 9f00 	ldrex	r9, [r4]
     586:	4581      	cmp	r9, r0
     588:	d108      	bne.n	59c <iot_image::board::edge::common::run+0x54>
     58a:	e844 1000 	strex	r0, r1, [r4]
     58e:	2800      	cmp	r0, #0
     590:	f04f 0000 	mov.w	r0, #0
     594:	bf08      	it	eq
     596:	f04f 30ff 	moveq.w	r0, #4294967295
     59a:	e002      	b.n	5a2 <iot_image::board::edge::common::run+0x5a>
     59c:	2000      	movs	r0, #0
     59e:	f3bf 8f2f 	clrex
     5a2:	07c0      	lsls	r0, r0, #31
     5a4:	4648      	mov	r0, r9
     5a6:	d0e9      	beq.n	57c <iot_image::board::edge::common::run+0x34>
     5a8:	ad63      	add	r5, sp, #396	; 0x18c
     5aa:	9805      	ldr	r0, [sp, #20]
     5ac:	9207      	str	r2, [sp, #28]
     5ae:	220a      	movs	r2, #10
     5b0:	4629      	mov	r1, r5
     5b2:	f000 fbfd 	bl	db0 <__aeabi_memcpy>
     5b6:	a909      	add	r1, sp, #36	; 0x24
     5b8:	f50d 7cbe 	add.w	ip, sp, #380	; 0x17c
     5bc:	c94c      	ldmia	r1!, {r2, r3, r6}
     5be:	4660      	mov	r0, ip
     5c0:	c04c      	stmia	r0!, {r2, r3, r6}
     5c2:	7809      	ldrb	r1, [r1, #0]
     5c4:	7001      	strb	r1, [r0, #0]
     5c6:	a85c      	add	r0, sp, #368	; 0x170
     5c8:	e895 004c 	ldmia.w	r5, {r2, r3, r6}
     5cc:	2500      	movs	r5, #0
     5ce:	4661      	mov	r1, ip
     5d0:	c04c      	stmia	r0!, {r2, r3, r6}
     5d2:	f10b 0025 	add.w	r0, fp, #37	; 0x25
     5d6:	220d      	movs	r2, #13
     5d8:	f88b 5024 	strb.w	r5, [fp, #36]	; 0x24
     5dc:	e9cb 5906 	strd	r5, r9, [fp, #24]
     5e0:	f8cb 5020 	str.w	r5, [fp, #32]
     5e4:	f8cb 500c 	str.w	r5, [fp, #12]
     5e8:	f8cb 5000 	str.w	r5, [fp]
     5ec:	f000 fbe0 	bl	db0 <__aeabi_memcpy>
     5f0:	2002      	movs	r0, #2
     5f2:	a95c      	add	r1, sp, #368	; 0x170
     5f4:	f88b 0032 	strb.w	r0, [fp, #50]	; 0x32
     5f8:	f10b 003c 	add.w	r0, fp, #60	; 0x3c
     5fc:	e9cb 850d 	strd	r8, r5, [fp, #52]	; 0x34
     600:	e891 004c 	ldmia.w	r1, {r2, r3, r6}
     604:	c04c      	stmia	r0!, {r2, r3, r6}
     606:	2201      	movs	r2, #1
     608:	9807      	ldr	r0, [sp, #28]
     60a:	f8cb 504a 	str.w	r5, [fp, #74]	; 0x4a
     60e:	f88b 5048 	strb.w	r5, [fp, #72]	; 0x48
     612:	f8dd b010 	ldr.w	fp, [sp, #16]
     616:	07c0      	lsls	r0, r0, #31
     618:	f8dd 8018 	ldr.w	r8, [sp, #24]
     61c:	d0ad      	beq.n	57a <iot_image::board::edge::common::run+0x32>
     61e:	ac09      	add	r4, sp, #36	; 0x24
     620:	4651      	mov	r1, sl
     622:	22a0      	movs	r2, #160	; 0xa0
     624:	4620      	mov	r0, r4
     626:	f000 fc69 	bl	efc <__aeabi_memcpy4>
     62a:	f104 004a 	add.w	r0, r4, #74	; 0x4a
     62e:	9006      	str	r0, [sp, #24]
     630:	2102      	movs	r1, #2
     632:	a832      	add	r0, sp, #200	; 0xc8
     634:	f50d 7bbe 	add.w	fp, sp, #380	; 0x17c
     638:	f50d 79c6 	add.w	r9, sp, #396	; 0x18c
     63c:	f04f 0800 	mov.w	r8, #0
     640:	9107      	str	r1, [sp, #28]
     642:	2100      	movs	r1, #0
     644:	f8ad 80c4 	strh.w	r8, [sp, #196]	; 0xc4
     648:	f8cd 80c8 	str.w	r8, [sp, #200]	; 0xc8
     64c:	f8cd 8170 	str.w	r8, [sp, #368]	; 0x170
     650:	f8ad 80cc 	strh.w	r8, [sp, #204]	; 0xcc
     654:	9104      	str	r1, [sp, #16]
     656:	e9cd 1100 	strd	r1, r1, [sp]
     65a:	eb00 0045 	add.w	r0, r0, r5, lsl #1
     65e:	9003      	str	r0, [sp, #12]
     660:	9801      	ldr	r0, [sp, #4]
     662:	a95c      	add	r1, sp, #368	; 0x170
     664:	3801      	subs	r0, #1
     666:	f000 0003 	and.w	r0, r0, #3
     66a:	4408      	add	r0, r1
     66c:	9002      	str	r0, [sp, #8]
     66e:	9205      	str	r2, [sp, #20]
     670:	f8cd 80d8 	str.w	r8, [sp, #216]	; 0xd8
     674:	4659      	mov	r1, fp
     676:	e9cd 8834 	strd	r8, r8, [sp, #208]	; 0xd0
     67a:	2003      	movs	r0, #3
     67c:	f8cd a17c 	str.w	sl, [sp, #380]	; 0x17c
     680:	df00      	svc	0
     682:	2800      	cmp	r0, #0
     684:	d0f4      	beq.n	670 <iot_image::board::edge::common::run+0x128>
     686:	4606      	mov	r6, r0
     688:	f44f 407f 	mov.w	r0, #65280	; 0xff00
     68c:	ea00 2016 	and.w	r0, r0, r6, lsr #8
     690:	b2b1      	uxth	r1, r6
     692:	ea40 2411 	orr.w	r4, r0, r1, lsr #8
     696:	b2f2      	uxtb	r2, r6
     698:	ea4f 6c16 	mov.w	ip, r6, lsr #24
     69c:	2a07      	cmp	r2, #7
     69e:	f000 80ab 	beq.w	7f8 <iot_image::board::edge::common::run+0x2b0>
     6a2:	2a08      	cmp	r2, #8
     6a4:	f000 8078 	beq.w	798 <iot_image::board::edge::common::run+0x250>
     6a8:	2a09      	cmp	r2, #9
     6aa:	bf08      	it	eq
     6ac:	ebb8 6f16 	cmpeq.w	r8, r6, lsr #24
     6b0:	f040 80dc 	bne.w	86c <iot_image::board::edge::common::run+0x324>
     6b4:	9807      	ldr	r0, [sp, #28]
     6b6:	b2c0      	uxtb	r0, r0
     6b8:	2802      	cmp	r0, #2
     6ba:	bf1c      	itt	ne
     6bc:	9805      	ldrne	r0, [sp, #20]
     6be:	f010 0001 	andsne.w	r0, r0, #1
     6c2:	f000 80d3 	beq.w	86c <iot_image::board::edge::common::run+0x324>
     6c6:	9804      	ldr	r0, [sp, #16]
     6c8:	4284      	cmp	r4, r0
     6ca:	f040 80cf 	bne.w	86c <iot_image::board::edge::common::run+0x324>
     6ce:	aa5c      	add	r2, sp, #368	; 0x170
     6d0:	2500      	movs	r5, #0
     6d2:	2000      	movs	r0, #0
     6d4:	5c11      	ldrb	r1, [r2, r0]
     6d6:	3001      	adds	r0, #1
     6d8:	2804      	cmp	r0, #4
     6da:	440d      	add	r5, r1
     6dc:	d1fa      	bne.n	6d4 <iot_image::board::edge::common::run+0x18c>
     6de:	f8bd 10cc 	ldrh.w	r1, [sp, #204]	; 0xcc
     6e2:	b2a8      	uxth	r0, r5
     6e4:	f827 5cca 	strh.w	r5, [r7, #-202]
     6e8:	4281      	cmp	r1, r0
     6ea:	f040 82bb 	bne.w	c64 <iot_image::board::edge::common::run+0x71c>
     6ee:	f8cd 80d8 	str.w	r8, [sp, #216]	; 0xd8
     6f2:	4659      	mov	r1, fp
     6f4:	e9cd 8834 	strd	r8, r8, [sp, #208]	; 0xd0
     6f8:	200a      	movs	r0, #10
     6fa:	f8cd a17c 	str.w	sl, [sp, #380]	; 0x17c
     6fe:	df00      	svc	0
     700:	2800      	cmp	r0, #0
     702:	f000 82b7 	beq.w	c74 <iot_image::board::edge::common::run+0x72c>
     706:	4604      	mov	r4, r0
     708:	f64f 7000 	movw	r0, #65280	; 0xff00
     70c:	f2c0 00ff 	movt	r0, #255	; 0xff
     710:	4659      	mov	r1, fp
     712:	4030      	ands	r0, r6
     714:	9005      	str	r0, [sp, #20]
     716:	f040 002d 	orr.w	r0, r0, #45	; 0x2d
     71a:	9034      	str	r0, [sp, #208]	; 0xd0
     71c:	2600      	movs	r6, #0
     71e:	f8cd a17c 	str.w	sl, [sp, #380]	; 0x17c
     722:	9834      	ldr	r0, [sp, #208]	; 0xd0
     724:	9063      	str	r0, [sp, #396]	; 0x18c
     726:	2004      	movs	r0, #4
     728:	9636      	str	r6, [sp, #216]	; 0xd8
     72a:	e9cd 9034 	strd	r9, r0, [sp, #208]	; 0xd0
     72e:	df00      	svc	0
     730:	9434      	str	r4, [sp, #208]	; 0xd0
     732:	2404      	movs	r4, #4
     734:	9636      	str	r6, [sp, #216]	; 0xd8
     736:	4659      	mov	r1, fp
     738:	9834      	ldr	r0, [sp, #208]	; 0xd0
     73a:	9063      	str	r0, [sp, #396]	; 0x18c
     73c:	2004      	movs	r0, #4
     73e:	e9cd 9434 	strd	r9, r4, [sp, #208]	; 0xd0
     742:	f8cd a17c 	str.w	sl, [sp, #380]	; 0x17c
     746:	df00      	svc	0
     748:	9636      	str	r6, [sp, #216]	; 0xd8
     74a:	e9cd 6634 	strd	r6, r6, [sp, #208]	; 0xd0
     74e:	4659      	mov	r1, fp
     750:	f8cd a17c 	str.w	sl, [sp, #380]	; 0x17c
     754:	2007      	movs	r0, #7
     756:	df00      	svc	0
     758:	9034      	str	r0, [sp, #208]	; 0xd0
     75a:	9636      	str	r6, [sp, #216]	; 0xd8
     75c:	4659      	mov	r1, fp
     75e:	9834      	ldr	r0, [sp, #208]	; 0xd0
     760:	9063      	str	r0, [sp, #396]	; 0x18c
     762:	2004      	movs	r0, #4
     764:	e9cd 9434 	strd	r9, r4, [sp, #208]	; 0xd0
     768:	f8cd a17c 	str.w	sl, [sp, #380]	; 0x17c
     76c:	df00      	svc	0
     76e:	f025 0003 	bic.w	r0, r5, #3
     772:	9905      	ldr	r1, [sp, #20]
     774:	ea41 5080 	orr.w	r0, r1, r0, lsl #22
     778:	4659      	mov	r1, fp
     77a:	f040 002c 	orr.w	r0, r0, #44	; 0x2c
     77e:	9034      	str	r0, [sp, #208]	; 0xd0
     780:	9636      	str	r6, [sp, #216]	; 0xd8
     782:	9834      	ldr	r0, [sp, #208]	; 0xd0
     784:	9063      	str	r0, [sp, #396]	; 0x18c
     786:	2000      	movs	r0, #0
     788:	9005      	str	r0, [sp, #20]
     78a:	2004      	movs	r0, #4
     78c:	e9cd 9434 	strd	r9, r4, [sp, #208]	; 0xd0
     790:	f8cd a17c 	str.w	sl, [sp, #380]	; 0x17c
     794:	df00      	svc	0
     796:	e76b      	b.n	670 <iot_image::board::edge::common::run+0x128>
     798:	9807      	ldr	r0, [sp, #28]
     79a:	b2c1      	uxtb	r1, r0
     79c:	2902      	cmp	r1, #2
     79e:	d065      	beq.n	86c <iot_image::board::edge::common::run+0x324>
     7a0:	9805      	ldr	r0, [sp, #20]
     7a2:	07c0      	lsls	r0, r0, #31
     7a4:	d162      	bne.n	86c <iot_image::board::edge::common::run+0x324>
     7a6:	9804      	ldr	r0, [sp, #16]
     7a8:	4284      	cmp	r4, r0
     7aa:	bf08      	it	eq
     7ac:	4561      	cmpeq	r1, ip
     7ae:	d15d      	bne.n	86c <iot_image::board::edge::common::run+0x324>
     7b0:	9a03      	ldr	r2, [sp, #12]
     7b2:	7811      	ldrb	r1, [r2, #0]
     7b4:	7850      	ldrb	r0, [r2, #1]
     7b6:	2901      	cmp	r1, #1
     7b8:	f882 8000 	strb.w	r8, [r2]
     7bc:	d104      	bne.n	7c8 <iot_image::board::edge::common::run+0x280>
     7be:	9902      	ldr	r1, [sp, #8]
     7c0:	7809      	ldrb	r1, [r1, #0]
     7c2:	4288      	cmp	r0, r1
     7c4:	f000 819e 	beq.w	b04 <iot_image::board::edge::common::run+0x5bc>
     7c8:	f64f 7000 	movw	r0, #65280	; 0xff00
     7cc:	21ff      	movs	r1, #255	; 0xff
     7ce:	f2c0 00ff 	movt	r0, #255	; 0xff
     7d2:	f2c0 7100 	movt	r1, #1792	; 0x700
     7d6:	4030      	ands	r0, r6
     7d8:	4408      	add	r0, r1
     7da:	4659      	mov	r1, fp
     7dc:	f100 7080 	add.w	r0, r0, #16777216	; 0x1000000
     7e0:	9034      	str	r0, [sp, #208]	; 0xd0
     7e2:	f8cd 80d8 	str.w	r8, [sp, #216]	; 0xd8
     7e6:	9834      	ldr	r0, [sp, #208]	; 0xd0
     7e8:	9063      	str	r0, [sp, #396]	; 0x18c
     7ea:	2004      	movs	r0, #4
     7ec:	e9cd 9034 	strd	r9, r0, [sp, #208]	; 0xd0
     7f0:	f8cd a17c 	str.w	sl, [sp, #380]	; 0x17c
     7f4:	df00      	svc	0
     7f6:	e73b      	b.n	670 <iot_image::board::edge::common::run+0x128>
     7f8:	9807      	ldr	r0, [sp, #28]
     7fa:	b2c0      	uxtb	r0, r0
     7fc:	2802      	cmp	r0, #2
     7fe:	d135      	bne.n	86c <iot_image::board::edge::common::run+0x324>
     800:	9806      	ldr	r0, [sp, #24]
     802:	ab32      	add	r3, sp, #200	; 0xc8
     804:	21a0      	movs	r1, #160	; 0xa0
     806:	b1c1      	cbz	r1, 83a <iot_image::board::edge::common::run+0x2f2>
     808:	f830 2b50 	ldrh.w	r2, [r0], #80
     80c:	3950      	subs	r1, #80	; 0x50
     80e:	42a2      	cmp	r2, r4
     810:	d1f9      	bne.n	806 <iot_image::board::edge::common::run+0x2be>
     812:	f810 1c52 	ldrb.w	r1, [r0, #-82]
     816:	2901      	cmp	r1, #1
     818:	d10f      	bne.n	83a <iot_image::board::edge::common::run+0x2f2>
     81a:	f810 9c51 	ldrb.w	r9, [r0, #-81]
     81e:	f1b9 0f7d 	cmp.w	r9, #125	; 0x7d
     822:	d80a      	bhi.n	83a <iot_image::board::edge::common::run+0x2f2>
     824:	2500      	movs	r5, #0
     826:	2104      	movs	r1, #4
     828:	f813 2015 	ldrb.w	r2, [r3, r5, lsl #1]
     82c:	2a01      	cmp	r2, #1
     82e:	f040 818b 	bne.w	b48 <iot_image::board::edge::common::run+0x600>
     832:	3902      	subs	r1, #2
     834:	f105 0501 	add.w	r5, r5, #1
     838:	d1f6      	bne.n	828 <iot_image::board::edge::common::run+0x2e0>
     83a:	f64f 7000 	movw	r0, #65280	; 0xff00
     83e:	21ff      	movs	r1, #255	; 0xff
     840:	f2c0 00ff 	movt	r0, #255	; 0xff
     844:	f2c0 7100 	movt	r1, #1792	; 0x700
     848:	4030      	ands	r0, r6
     84a:	f50d 79c6 	add.w	r9, sp, #396	; 0x18c
     84e:	4308      	orrs	r0, r1
     850:	9034      	str	r0, [sp, #208]	; 0xd0
     852:	f8cd 80d8 	str.w	r8, [sp, #216]	; 0xd8
     856:	4659      	mov	r1, fp
     858:	9834      	ldr	r0, [sp, #208]	; 0xd0
     85a:	9063      	str	r0, [sp, #396]	; 0x18c
     85c:	2004      	movs	r0, #4
     85e:	9035      	str	r0, [sp, #212]	; 0xd4
     860:	f8cd 90d0 	str.w	r9, [sp, #208]	; 0xd0
     864:	f8cd a17c 	str.w	sl, [sp, #380]	; 0x17c
     868:	df00      	svc	0
     86a:	e701      	b.n	670 <iot_image::board::edge::common::run+0x128>
     86c:	2c00      	cmp	r4, #0
     86e:	f000 8101 	beq.w	a74 <iot_image::board::edge::common::run+0x52c>
     872:	2a01      	cmp	r2, #1
     874:	d142      	bne.n	8fc <iot_image::board::edge::common::run+0x3b4>
     876:	f8bd 10c4 	ldrh.w	r1, [sp, #196]	; 0xc4
     87a:	f64f 70ff 	movw	r0, #65535	; 0xffff
     87e:	22ff      	movs	r2, #255	; 0xff
     880:	4281      	cmp	r1, r0
     882:	f000 80f8 	beq.w	a76 <iot_image::board::edge::common::run+0x52e>
     886:	3101      	adds	r1, #1
     888:	42a1      	cmp	r1, r4
     88a:	bf08      	it	eq
     88c:	ebb8 6f56 	cmpeq.w	r8, r6, lsr #25
     890:	f040 80f1 	bne.w	a76 <iot_image::board::edge::common::run+0x52e>
     894:	eb0c 008c 	add.w	r0, ip, ip, lsl #2
     898:	a909      	add	r1, sp, #36	; 0x24
     89a:	eb01 1000 	add.w	r0, r1, r0, lsl #4
     89e:	f8b0 104a 	ldrh.w	r1, [r0, #74]	; 0x4a
     8a2:	2900      	cmp	r1, #0
     8a4:	f040 80e7 	bne.w	a76 <iot_image::board::edge::common::run+0x52e>
     8a8:	f890 1032 	ldrb.w	r1, [r0, #50]	; 0x32
     8ac:	2902      	cmp	r1, #2
     8ae:	bf04      	itt	eq
     8b0:	f890 1024 	ldrbeq.w	r1, [r0, #36]	; 0x24
     8b4:	2900      	cmpeq	r1, #0
     8b6:	f040 80de 	bne.w	a76 <iot_image::board::edge::common::run+0x52e>
     8ba:	6a01      	ldr	r1, [r0, #32]
     8bc:	3101      	adds	r1, #1
     8be:	f000 80da 	beq.w	a76 <iot_image::board::edge::common::run+0x52e>
     8c2:	6b43      	ldr	r3, [r0, #52]	; 0x34
     8c4:	2501      	movs	r5, #1
     8c6:	69c2      	ldr	r2, [r0, #28]
     8c8:	2b00      	cmp	r3, #0
     8ca:	f880 5024 	strb.w	r5, [r0, #36]	; 0x24
     8ce:	6201      	str	r1, [r0, #32]
     8d0:	f8c0 8034 	str.w	r8, [r0, #52]	; 0x34
     8d4:	f000 81d5 	beq.w	c82 <iot_image::board::edge::common::run+0x73a>
     8d8:	f883 8000 	strb.w	r8, [r3]
     8dc:	f8a0 804c 	strh.w	r8, [r0, #76]	; 0x4c
     8e0:	f8a0 404a 	strh.w	r4, [r0, #74]	; 0x4a
     8e4:	e9c0 530e 	strd	r5, r3, [r0, #56]	; 0x38
     8e8:	e9c0 2110 	strd	r2, r1, [r0, #64]	; 0x40
     8ec:	f880 8032 	strb.w	r8, [r0, #50]	; 0x32
     8f0:	8605      	strh	r5, [r0, #48]	; 0x30
     8f2:	e9c0 210a 	strd	r2, r1, [r0, #40]	; 0x28
     8f6:	f8ad 40c4 	strh.w	r4, [sp, #196]	; 0xc4
     8fa:	e0f9      	b.n	af0 <iot_image::board::edge::common::run+0x5a8>
     8fc:	9906      	ldr	r1, [sp, #24]
     8fe:	23a0      	movs	r3, #160	; 0xa0
     900:	2b00      	cmp	r3, #0
     902:	f000 80b7 	beq.w	a74 <iot_image::board::edge::common::run+0x52c>
     906:	460d      	mov	r5, r1
     908:	f101 0050 	add.w	r0, r1, #80	; 0x50
     90c:	f835 194a 	ldrh.w	r1, [r5], #-74
     910:	3b50      	subs	r3, #80	; 0x50
     912:	42a1      	cmp	r1, r4
     914:	4601      	mov	r1, r0
     916:	d1f3      	bne.n	900 <iot_image::board::edge::common::run+0x3b8>
     918:	1e91      	subs	r1, r2, #2
     91a:	2904      	cmp	r1, #4
     91c:	f200 80aa 	bhi.w	a74 <iot_image::board::edge::common::run+0x52c>
     920:	e8df f001 	tbb	[pc, r1]
     924:	442c6f03 	.word	0x442c6f03
     928:	0017      	.short	0x0017
     92a:	0e70      	lsrs	r0, r6, #25
     92c:	22ff      	movs	r2, #255	; 0xff
     92e:	283e      	cmp	r0, #62	; 0x3e
     930:	f200 80a1 	bhi.w	a76 <iot_image::board::edge::common::run+0x52e>
     934:	f895 004c 	ldrb.w	r0, [r5, #76]	; 0x4c
     938:	07c0      	lsls	r0, r0, #31
     93a:	bf04      	itt	eq
     93c:	6ba8      	ldreq	r0, [r5, #56]	; 0x38
     93e:	2801      	cmpeq	r0, #1
     940:	f040 8099 	bne.w	a76 <iot_image::board::edge::common::run+0x52e>
     944:	6be8      	ldr	r0, [r5, #60]	; 0x3c
     946:	f880 c000 	strb.w	ip, [r0]
     94a:	2001      	movs	r0, #1
     94c:	f885 004c 	strb.w	r0, [r5, #76]	; 0x4c
     950:	e068      	b.n	a24 <iot_image::board::edge::common::run+0x4dc>
     952:	f895 0032 	ldrb.w	r0, [r5, #50]	; 0x32
     956:	2802      	cmp	r0, #2
     958:	f000 808c 	beq.w	a74 <iot_image::board::edge::common::run+0x52c>
     95c:	f895 0030 	ldrb.w	r0, [r5, #48]	; 0x30
     960:	f885 8030 	strb.w	r8, [r5, #48]	; 0x30
     964:	2801      	cmp	r0, #1
     966:	f040 8085 	bne.w	a74 <iot_image::board::edge::common::run+0x52c>
     96a:	6b68      	ldr	r0, [r5, #52]	; 0x34
     96c:	2800      	cmp	r0, #0
     96e:	d059      	beq.n	a24 <iot_image::board::edge::common::run+0x4dc>
     970:	2002      	movs	r0, #2
     972:	f885 8024 	strb.w	r8, [r5, #36]	; 0x24
     976:	f885 0032 	strb.w	r0, [r5, #50]	; 0x32
     97a:	e053      	b.n	a24 <iot_image::board::edge::common::run+0x4dc>
     97c:	6ba8      	ldr	r0, [r5, #56]	; 0x38
     97e:	2802      	cmp	r0, #2
     980:	d178      	bne.n	a74 <iot_image::board::edge::common::run+0x52c>
     982:	f895 1032 	ldrb.w	r1, [r5, #50]	; 0x32
     986:	6be8      	ldr	r0, [r5, #60]	; 0x3c
     988:	2902      	cmp	r1, #2
     98a:	f8c5 8038 	str.w	r8, [r5, #56]	; 0x38
     98e:	d00b      	beq.n	9a8 <iot_image::board::edge::common::run+0x460>
     990:	6c29      	ldr	r1, [r5, #64]	; 0x40
     992:	6aaa      	ldr	r2, [r5, #40]	; 0x28
     994:	428a      	cmp	r2, r1
     996:	d107      	bne.n	9a8 <iot_image::board::edge::common::run+0x460>
     998:	6c69      	ldr	r1, [r5, #68]	; 0x44
     99a:	6aea      	ldr	r2, [r5, #44]	; 0x2c
     99c:	428a      	cmp	r2, r1
     99e:	bf04      	itt	eq
     9a0:	6b69      	ldreq	r1, [r5, #52]	; 0x34
     9a2:	2900      	cmpeq	r1, #0
     9a4:	f000 80a7 	beq.w	af6 <iot_image::board::edge::common::run+0x5ae>
     9a8:	b3e0      	cbz	r0, a24 <iot_image::board::edge::common::run+0x4dc>
     9aa:	e154      	b.n	c56 <iot_image::board::edge::common::run+0x70e>
     9ac:	f895 004c 	ldrb.w	r0, [r5, #76]	; 0x4c
     9b0:	2800      	cmp	r0, #0
     9b2:	d05f      	beq.n	a74 <iot_image::board::edge::common::run+0x52c>
     9b4:	f895 004d 	ldrb.w	r0, [r5, #77]	; 0x4d
     9b8:	2800      	cmp	r0, #0
     9ba:	d15b      	bne.n	a74 <iot_image::board::edge::common::run+0x52c>
     9bc:	f895 0032 	ldrb.w	r0, [r5, #50]	; 0x32
     9c0:	2802      	cmp	r0, #2
     9c2:	d057      	beq.n	a74 <iot_image::board::edge::common::run+0x52c>
     9c4:	69a8      	ldr	r0, [r5, #24]
     9c6:	2801      	cmp	r0, #1
     9c8:	f200 8142 	bhi.w	c50 <iot_image::board::edge::common::run+0x708>
     9cc:	eb00 0140 	add.w	r1, r0, r0, lsl #1
     9d0:	f855 1021 	ldr.w	r1, [r5, r1, lsl #2]
     9d4:	2900      	cmp	r1, #0
     9d6:	bf18      	it	ne
     9d8:	f1c0 0001 	rsbne	r0, r0, #1
     9dc:	eb00 0040 	add.w	r0, r0, r0, lsl #1
     9e0:	f855 1020 	ldr.w	r1, [r5, r0, lsl #2]
     9e4:	2900      	cmp	r1, #0
     9e6:	d145      	bne.n	a74 <iot_image::board::edge::common::run+0x52c>
     9e8:	e9d5 120a 	ldrd	r1, r2, [r5, #40]	; 0x28
     9ec:	eb05 0080 	add.w	r0, r5, r0, lsl #2
     9f0:	2301      	movs	r3, #1
     9f2:	6082      	str	r2, [r0, #8]
     9f4:	e9c0 3100 	strd	r3, r1, [r0]
     9f8:	f885 304d 	strb.w	r3, [r5, #77]	; 0x4d
     9fc:	f885 3031 	strb.w	r3, [r5, #49]	; 0x31
     a00:	e010      	b.n	a24 <iot_image::board::edge::common::run+0x4dc>
     a02:	f895 004c 	ldrb.w	r0, [r5, #76]	; 0x4c
     a06:	b940      	cbnz	r0, a1a <iot_image::board::edge::common::run+0x4d2>
     a08:	f895 0032 	ldrb.w	r0, [r5, #50]	; 0x32
     a0c:	22ff      	movs	r2, #255	; 0xff
     a0e:	2802      	cmp	r0, #2
     a10:	d031      	beq.n	a76 <iot_image::board::edge::common::run+0x52e>
     a12:	f895 0030 	ldrb.w	r0, [r5, #48]	; 0x30
     a16:	07c0      	lsls	r0, r0, #31
     a18:	d12d      	bne.n	a76 <iot_image::board::edge::common::run+0x52e>
     a1a:	6ba8      	ldr	r0, [r5, #56]	; 0x38
     a1c:	2801      	cmp	r0, #1
     a1e:	d129      	bne.n	a74 <iot_image::board::edge::common::run+0x52c>
     a20:	2002      	movs	r0, #2
     a22:	63a8      	str	r0, [r5, #56]	; 0x38
     a24:	69a8      	ldr	r0, [r5, #24]
     a26:	2801      	cmp	r0, #1
     a28:	f200 8112 	bhi.w	c50 <iot_image::board::edge::common::run+0x708>
     a2c:	eb00 0040 	add.w	r0, r0, r0, lsl #1
     a30:	f855 1020 	ldr.w	r1, [r5, r0, lsl #2]
     a34:	f845 8020 	str.w	r8, [r5, r0, lsl #2]
     a38:	07c9      	lsls	r1, r1, #31
     a3a:	d032      	beq.n	aa2 <iot_image::board::edge::common::run+0x55a>
     a3c:	eb05 0080 	add.w	r0, r5, r0, lsl #2
     a40:	e9d0 1301 	ldrd	r1, r3, [r0, #4]
     a44:	4628      	mov	r0, r5
     a46:	f810 2f32 	ldrb.w	r2, [r0, #50]!
     a4a:	f850 4c1a 	ldr.w	r4, [r0, #-26]
     a4e:	2a02      	cmp	r2, #2
     a50:	f1c4 0401 	rsb	r4, r4, #1
     a54:	f840 4c1a 	str.w	r4, [r0, #-26]
     a58:	d045      	beq.n	ae6 <iot_image::board::edge::common::run+0x59e>
     a5a:	6aac      	ldr	r4, [r5, #40]	; 0x28
     a5c:	42a1      	cmp	r1, r4
     a5e:	bf04      	itt	eq
     a60:	6ae9      	ldreq	r1, [r5, #44]	; 0x2c
     a62:	428b      	cmpeq	r3, r1
     a64:	d122      	bne.n	aac <iot_image::board::edge::common::run+0x564>
     a66:	2101      	movs	r1, #1
     a68:	f885 1032 	strb.w	r1, [r5, #50]	; 0x32
     a6c:	f895 1030 	ldrb.w	r1, [r5, #48]	; 0x30
     a70:	bb09      	cbnz	r1, ab6 <iot_image::board::edge::common::run+0x56e>
     a72:	e02d      	b.n	ad0 <iot_image::board::edge::common::run+0x588>
     a74:	22ff      	movs	r2, #255	; 0xff
     a76:	f64f 7000 	movw	r0, #65280	; 0xff00
     a7a:	b2d1      	uxtb	r1, r2
     a7c:	f2c0 00ff 	movt	r0, #255	; 0xff
     a80:	4030      	ands	r0, r6
     a82:	ea40 6006 	orr.w	r0, r0, r6, lsl #24
     a86:	4308      	orrs	r0, r1
     a88:	9034      	str	r0, [sp, #208]	; 0xd0
     a8a:	f8cd 80d8 	str.w	r8, [sp, #216]	; 0xd8
     a8e:	4659      	mov	r1, fp
     a90:	9834      	ldr	r0, [sp, #208]	; 0xd0
     a92:	9063      	str	r0, [sp, #396]	; 0x18c
     a94:	2004      	movs	r0, #4
     a96:	e9cd 9034 	strd	r9, r0, [sp, #208]	; 0xd0
     a9a:	f8cd a17c 	str.w	sl, [sp, #380]	; 0x17c
     a9e:	df00      	svc	0
     aa0:	e5e6      	b.n	670 <iot_image::board::edge::common::run+0x128>
     aa2:	4628      	mov	r0, r5
     aa4:	f810 2f32 	ldrb.w	r2, [r0, #50]!
     aa8:	2a02      	cmp	r2, #2
     aaa:	d01c      	beq.n	ae6 <iot_image::board::edge::common::run+0x59e>
     aac:	f895 1030 	ldrb.w	r1, [r5, #48]	; 0x30
     ab0:	b171      	cbz	r1, ad0 <iot_image::board::edge::common::run+0x588>
     ab2:	07d0      	lsls	r0, r2, #31
     ab4:	d01c      	beq.n	af0 <iot_image::board::edge::common::run+0x5a8>
     ab6:	6b68      	ldr	r0, [r5, #52]	; 0x34
     ab8:	b1d0      	cbz	r0, af0 <iot_image::board::edge::common::run+0x5a8>
     aba:	2102      	movs	r1, #2
     abc:	f885 8024 	strb.w	r8, [r5, #36]	; 0x24
     ac0:	f885 1032 	strb.w	r1, [r5, #50]	; 0x32
     ac4:	2101      	movs	r1, #1
     ac6:	7800      	ldrb	r0, [r0, #0]
     ac8:	f885 1048 	strb.w	r1, [r5, #72]	; 0x48
     acc:	2149      	movs	r1, #73	; 0x49
     ace:	e005      	b.n	adc <iot_image::board::edge::common::run+0x594>
     ad0:	6b69      	ldr	r1, [r5, #52]	; 0x34
     ad2:	b169      	cbz	r1, af0 <iot_image::board::edge::common::run+0x5a8>
     ad4:	2102      	movs	r1, #2
     ad6:	7001      	strb	r1, [r0, #0]
     ad8:	2000      	movs	r0, #0
     ada:	2124      	movs	r1, #36	; 0x24
     adc:	5468      	strb	r0, [r5, r1]
     ade:	f895 0032 	ldrb.w	r0, [r5, #50]	; 0x32
     ae2:	2802      	cmp	r0, #2
     ae4:	d104      	bne.n	af0 <iot_image::board::edge::common::run+0x5a8>
     ae6:	f895 0048 	ldrb.w	r0, [r5, #72]	; 0x48
     aea:	b908      	cbnz	r0, af0 <iot_image::board::edge::common::run+0x5a8>
     aec:	f8a5 804a 	strh.w	r8, [r5, #74]	; 0x4a
     af0:	f046 0280 	orr.w	r2, r6, #128	; 0x80
     af4:	e7bf      	b.n	a76 <iot_image::board::edge::common::run+0x52e>
     af6:	6368      	str	r0, [r5, #52]	; 0x34
     af8:	f895 0030 	ldrb.w	r0, [r5, #48]	; 0x30
     afc:	2800      	cmp	r0, #0
     afe:	f43f af37 	beq.w	970 <iot_image::board::edge::common::run+0x428>
     b02:	e78f      	b.n	a24 <iot_image::board::edge::common::run+0x4dc>
     b04:	9800      	ldr	r0, [sp, #0]
     b06:	f64f 7100 	movw	r1, #65280	; 0xff00
     b0a:	9c07      	ldr	r4, [sp, #28]
     b0c:	f2c0 01ff 	movt	r1, #255	; 0xff
     b10:	4031      	ands	r1, r6
     b12:	4060      	eors	r0, r4
     b14:	07c0      	lsls	r0, r0, #31
     b16:	4620      	mov	r0, r4
     b18:	bf18      	it	ne
     b1a:	f040 0002 	orrne.w	r0, r0, #2
     b1e:	ea41 6000 	orr.w	r0, r1, r0, lsl #24
     b22:	4659      	mov	r1, fp
     b24:	f040 002e 	orr.w	r0, r0, #46	; 0x2e
     b28:	9034      	str	r0, [sp, #208]	; 0xd0
     b2a:	f8cd 80d8 	str.w	r8, [sp, #216]	; 0xd8
     b2e:	9834      	ldr	r0, [sp, #208]	; 0xd0
     b30:	9063      	str	r0, [sp, #396]	; 0x18c
     b32:	2004      	movs	r0, #4
     b34:	e9cd 9034 	strd	r9, r0, [sp, #208]	; 0xd0
     b38:	f8cd a17c 	str.w	sl, [sp, #380]	; 0x17c
     b3c:	df00      	svc	0
     b3e:	9400      	str	r4, [sp, #0]
     b40:	2002      	movs	r0, #2
     b42:	9a05      	ldr	r2, [sp, #20]
     b44:	9007      	str	r0, [sp, #28]
     b46:	e592      	b.n	66e <iot_image::board::edge::common::run+0x126>
     b48:	9a01      	ldr	r2, [sp, #4]
     b4a:	f50d 7cb8 	add.w	ip, sp, #368	; 0x170
     b4e:	2101      	movs	r1, #1
     b50:	f820 8c50 	strh.w	r8, [r0, #-80]
     b54:	f800 8c52 	strb.w	r8, [r0, #-82]
     b58:	eb03 0045 	add.w	r0, r3, r5, lsl #1
     b5c:	f803 1015 	strb.w	r1, [r3, r5, lsl #1]
     b60:	f1b9 0f4f 	cmp.w	r9, #79	; 0x4f
     b64:	f81c 1002 	ldrb.w	r1, [ip, r2]
     b68:	f880 9001 	strb.w	r9, [r0, #1]
     b6c:	f8bd 00cc 	ldrh.w	r0, [sp, #204]	; 0xcc
     b70:	f80c 9002 	strb.w	r9, [ip, r2]
     b74:	eba0 0001 	sub.w	r0, r0, r1
     b78:	4448      	add	r0, r9
     b7a:	f8ad 00cc 	strh.w	r0, [sp, #204]	; 0xcc
     b7e:	f04f 0000 	mov.w	r0, #0
     b82:	bf88      	it	hi
     b84:	2001      	movhi	r0, #1
     b86:	9005      	str	r0, [sp, #20]
     b88:	1c50      	adds	r0, r2, #1
     b8a:	f1b9 0f4f 	cmp.w	r9, #79	; 0x4f
     b8e:	f000 0003 	and.w	r0, r0, #3
     b92:	9001      	str	r0, [sp, #4]
     b94:	d931      	bls.n	bfa <iot_image::board::edge::common::run+0x6b2>
     b96:	f64f 7000 	movw	r0, #65280	; 0xff00
     b9a:	e9cd 8835 	strd	r8, r8, [sp, #212]	; 0xd4
     b9e:	f2c0 00ff 	movt	r0, #255	; 0xff
     ba2:	4006      	ands	r6, r0
     ba4:	f046 0009 	orr.w	r0, r6, #9
     ba8:	9034      	str	r0, [sp, #208]	; 0xd0
     baa:	f8cd a17c 	str.w	sl, [sp, #380]	; 0x17c
     bae:	4659      	mov	r1, fp
     bb0:	2001      	movs	r0, #1
     bb2:	df00      	svc	0
     bb4:	9007      	str	r0, [sp, #28]
     bb6:	ea46 6009 	orr.w	r0, r6, r9, lsl #24
     bba:	2604      	movs	r6, #4
     bbc:	f040 0029 	orr.w	r0, r0, #41	; 0x29
     bc0:	9034      	str	r0, [sp, #208]	; 0xd0
     bc2:	f8cd 80d8 	str.w	r8, [sp, #216]	; 0xd8
     bc6:	f50d 79c6 	add.w	r9, sp, #396	; 0x18c
     bca:	9834      	ldr	r0, [sp, #208]	; 0xd0
     bcc:	4659      	mov	r1, fp
     bce:	9063      	str	r0, [sp, #396]	; 0x18c
     bd0:	2004      	movs	r0, #4
     bd2:	9635      	str	r6, [sp, #212]	; 0xd4
     bd4:	f8cd 90d0 	str.w	r9, [sp, #208]	; 0xd0
     bd8:	f8cd a17c 	str.w	sl, [sp, #380]	; 0x17c
     bdc:	df00      	svc	0
     bde:	9807      	ldr	r0, [sp, #28]
     be0:	4659      	mov	r1, fp
     be2:	9034      	str	r0, [sp, #208]	; 0xd0
     be4:	f8cd 80d8 	str.w	r8, [sp, #216]	; 0xd8
     be8:	9834      	ldr	r0, [sp, #208]	; 0xd0
     bea:	9063      	str	r0, [sp, #396]	; 0x18c
     bec:	2004      	movs	r0, #4
     bee:	e9cd 9634 	strd	r9, r6, [sp, #208]	; 0xd0
     bf2:	f8cd a17c 	str.w	sl, [sp, #380]	; 0x17c
     bf6:	df00      	svc	0
     bf8:	e025      	b.n	c46 <iot_image::board::edge::common::run+0x6fe>
     bfa:	f64f 7000 	movw	r0, #65280	; 0xff00
     bfe:	4659      	mov	r1, fp
     c00:	f2c0 00ff 	movt	r0, #255	; 0xff
     c04:	4006      	ands	r6, r0
     c06:	ea46 6009 	orr.w	r0, r6, r9, lsl #24
     c0a:	f50d 79c6 	add.w	r9, sp, #396	; 0x18c
     c0e:	f040 0029 	orr.w	r0, r0, #41	; 0x29
     c12:	9034      	str	r0, [sp, #208]	; 0xd0
     c14:	f8cd 80d8 	str.w	r8, [sp, #216]	; 0xd8
     c18:	9834      	ldr	r0, [sp, #208]	; 0xd0
     c1a:	9063      	str	r0, [sp, #396]	; 0x18c
     c1c:	2004      	movs	r0, #4
     c1e:	9035      	str	r0, [sp, #212]	; 0xd4
     c20:	f8cd 90d0 	str.w	r9, [sp, #208]	; 0xd0
     c24:	f8cd a17c 	str.w	sl, [sp, #380]	; 0x17c
     c28:	df00      	svc	0
     c2a:	f046 002a 	orr.w	r0, r6, #42	; 0x2a
     c2e:	9034      	str	r0, [sp, #208]	; 0xd0
     c30:	f8cd 80d8 	str.w	r8, [sp, #216]	; 0xd8
     c34:	4659      	mov	r1, fp
     c36:	9834      	ldr	r0, [sp, #208]	; 0xd0
     c38:	9063      	str	r0, [sp, #396]	; 0x18c
     c3a:	2004      	movs	r0, #4
     c3c:	e9cd 9034 	strd	r9, r0, [sp, #208]	; 0xd0
     c40:	f8cd a17c 	str.w	sl, [sp, #380]	; 0x17c
     c44:	df00      	svc	0
     c46:	9a05      	ldr	r2, [sp, #20]
     c48:	a832      	add	r0, sp, #200	; 0xc8
     c4a:	9207      	str	r2, [sp, #28]
     c4c:	9404      	str	r4, [sp, #16]
     c4e:	e504      	b.n	65a <iot_image::board::edge::common::run+0x112>
     c50:	2102      	movs	r1, #2
     c52:	f000 f83e 	bl	cd2 <core::panicking::panic_bounds_check>
     c56:	f640 70c8 	movw	r0, #4040	; 0xfc8
     c5a:	2109      	movs	r1, #9
     c5c:	f2c0 0000 	movt	r0, #0
     c60:	f000 f84c 	bl	cfc <core::option::expect_failed>
     c64:	2000      	movs	r0, #0
     c66:	f1a7 01ca 	sub.w	r1, r7, #202	; 0xca
     c6a:	9034      	str	r0, [sp, #208]	; 0xd0
     c6c:	a833      	add	r0, sp, #204	; 0xcc
     c6e:	aa34      	add	r2, sp, #208	; 0xd0
     c70:	f7ff fa36 	bl	e0 <core::panicking::assert_failed>
     c74:	f241 0029 	movw	r0, #4137	; 0x1029
     c78:	211e      	movs	r1, #30
     c7a:	f2c0 0000 	movt	r0, #0
     c7e:	f000 f83d 	bl	cfc <core::option::expect_failed>
     c82:	f640 70d1 	movw	r0, #4049	; 0xfd1
     c86:	211e      	movs	r1, #30
     c88:	f2c0 0000 	movt	r0, #0
     c8c:	f000 f836 	bl	cfc <core::option::expect_failed>
     c90:	f000 f82b 	bl	cea <core::option::unwrap_failed>
