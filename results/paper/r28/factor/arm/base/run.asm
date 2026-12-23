     548:	b580      	push	{r7, lr}
     54a:	466f      	mov	r7, sp
     54c:	b0ee      	sub	sp, #440	; 0x1b8
     54e:	2000      	movs	r0, #0
     550:	f10d 052a 	add.w	r5, sp, #42	; 0x2a
     554:	f8ad 002a 	strh.w	r0, [sp, #42]	; 0x2a
     558:	1c68      	adds	r0, r5, #1
     55a:	9009      	str	r0, [sp, #36]	; 0x24
     55c:	a80b      	add	r0, sp, #44	; 0x2c
     55e:	3003      	adds	r0, #3
     560:	f10d 0aec 	add.w	sl, sp, #236	; 0xec
     564:	f240 081c 	movw	r8, #28
     568:	9008      	str	r0, [sp, #32]
     56a:	f10a 0058 	add.w	r0, sl, #88	; 0x58
     56e:	9007      	str	r0, [sp, #28]
     570:	2000      	movs	r0, #0
     572:	f2c2 0800 	movt	r8, #8192	; 0x2000
     576:	46d3      	mov	fp, sl
     578:	9001      	str	r0, [sp, #4]
     57a:	f8d8 0000 	ldr.w	r0, [r8]
     57e:	1c41      	adds	r1, r0, #1
     580:	f080 8362 	bcs.w	c48 <iot_image::board::edge::common::run+0x700>
     584:	e858 9f00 	ldrex	r9, [r8]
     588:	4581      	cmp	r9, r0
     58a:	d108      	bne.n	59e <iot_image::board::edge::common::run+0x56>
     58c:	e848 1000 	strex	r0, r1, [r8]
     590:	2800      	cmp	r0, #0
     592:	f04f 0000 	mov.w	r0, #0
     596:	bf08      	it	eq
     598:	f04f 30ff 	moveq.w	r0, #4294967295
     59c:	e002      	b.n	5a4 <iot_image::board::edge::common::run+0x5c>
     59e:	2000      	movs	r0, #0
     5a0:	f3bf 8f2f 	clrex
     5a4:	07c0      	lsls	r0, r0, #31
     5a6:	4648      	mov	r0, r9
     5a8:	d0e9      	beq.n	57e <iot_image::board::edge::common::run+0x36>
     5aa:	9808      	ldr	r0, [sp, #32]
     5ac:	a96b      	add	r1, sp, #428	; 0x1ac
     5ae:	220a      	movs	r2, #10
     5b0:	f000 fbf3 	bl	d9a <__aeabi_memcpy>
     5b4:	a90b      	add	r1, sp, #44	; 0x2c
     5b6:	ac67      	add	r4, sp, #412	; 0x19c
     5b8:	c94c      	ldmia	r1!, {r2, r3, r6}
     5ba:	4620      	mov	r0, r4
     5bc:	c04c      	stmia	r0!, {r2, r3, r6}
     5be:	2600      	movs	r6, #0
     5c0:	220d      	movs	r2, #13
     5c2:	7809      	ldrb	r1, [r1, #0]
     5c4:	7001      	strb	r1, [r0, #0]
     5c6:	f10b 0025 	add.w	r0, fp, #37	; 0x25
     5ca:	4621      	mov	r1, r4
     5cc:	f88b 6024 	strb.w	r6, [fp, #36]	; 0x24
     5d0:	e9cb 6906 	strd	r6, r9, [fp, #24]
     5d4:	f8cb 6020 	str.w	r6, [fp, #32]
     5d8:	f8cb 600c 	str.w	r6, [fp, #12]
     5dc:	f8cb 6000 	str.w	r6, [fp]
     5e0:	f000 fbdb 	bl	d9a <__aeabi_memcpy>
     5e4:	2002      	movs	r0, #2
     5e6:	e9cb 560d 	strd	r5, r6, [fp, #52]	; 0x34
     5ea:	f88b 0032 	strb.w	r0, [fp, #50]	; 0x32
     5ee:	9801      	ldr	r0, [sp, #4]
     5f0:	f8cb 6052 	str.w	r6, [fp, #82]	; 0x52
     5f4:	f88b 6050 	strb.w	r6, [fp, #80]	; 0x50
     5f8:	f8cb 6044 	str.w	r6, [fp, #68]	; 0x44
     5fc:	07c0      	lsls	r0, r0, #31
     5fe:	f8dd b01c 	ldr.w	fp, [sp, #28]
     602:	f04f 0001 	mov.w	r0, #1
     606:	9d09      	ldr	r5, [sp, #36]	; 0x24
     608:	9001      	str	r0, [sp, #4]
     60a:	d0b6      	beq.n	57a <iot_image::board::edge::common::run+0x32>
     60c:	ac0b      	add	r4, sp, #44	; 0x2c
     60e:	4651      	mov	r1, sl
     610:	22b0      	movs	r2, #176	; 0xb0
     612:	4620      	mov	r0, r4
     614:	f000 fc67 	bl	ee6 <__aeabi_memcpy4>
     618:	f104 0052 	add.w	r0, r4, #82	; 0x52
     61c:	9008      	str	r0, [sp, #32]
     61e:	2202      	movs	r2, #2
     620:	a838      	add	r0, sp, #224	; 0xe0
     622:	f50d 7bce 	add.w	fp, sp, #412	; 0x19c
     626:	a939      	add	r1, sp, #228	; 0xe4
     628:	f50d 79d6 	add.w	r9, sp, #428	; 0x1ac
     62c:	f04f 0800 	mov.w	r8, #0
     630:	9209      	str	r2, [sp, #36]	; 0x24
     632:	2200      	movs	r2, #0
     634:	f8ad 80dc 	strh.w	r8, [sp, #220]	; 0xdc
     638:	e9cd 8838 	strd	r8, r8, [sp, #224]	; 0xe0
     63c:	f8ad 80e8 	strh.w	r8, [sp, #232]	; 0xe8
     640:	9206      	str	r2, [sp, #24]
     642:	e9cd 2202 	strd	r2, r2, [sp, #8]
     646:	eb00 0045 	add.w	r0, r0, r5, lsl #1
     64a:	9005      	str	r0, [sp, #20]
     64c:	9803      	ldr	r0, [sp, #12]
     64e:	3801      	subs	r0, #1
     650:	f000 0003 	and.w	r0, r0, #3
     654:	4408      	add	r0, r1
     656:	9004      	str	r0, [sp, #16]
     658:	9307      	str	r3, [sp, #28]
     65a:	f8cd 80f4 	str.w	r8, [sp, #244]	; 0xf4
     65e:	4659      	mov	r1, fp
     660:	e9cd 883b 	strd	r8, r8, [sp, #236]	; 0xec
     664:	2003      	movs	r0, #3
     666:	f8cd a19c 	str.w	sl, [sp, #412]	; 0x19c
     66a:	df00      	svc	0
     66c:	2800      	cmp	r0, #0
     66e:	d0f4      	beq.n	65a <iot_image::board::edge::common::run+0x112>
     670:	4606      	mov	r6, r0
     672:	f44f 407f 	mov.w	r0, #65280	; 0xff00
     676:	ea00 2016 	and.w	r0, r0, r6, lsr #8
     67a:	b2b1      	uxth	r1, r6
     67c:	ea40 2411 	orr.w	r4, r0, r1, lsr #8
     680:	b2f2      	uxtb	r2, r6
     682:	ea4f 6c16 	mov.w	ip, r6, lsr #24
     686:	2a07      	cmp	r2, #7
     688:	f000 80ab 	beq.w	7e2 <iot_image::board::edge::common::run+0x29a>
     68c:	2a08      	cmp	r2, #8
     68e:	f000 8078 	beq.w	782 <iot_image::board::edge::common::run+0x23a>
     692:	2a09      	cmp	r2, #9
     694:	bf08      	it	eq
     696:	ebb8 6f16 	cmpeq.w	r8, r6, lsr #24
     69a:	f040 80dc 	bne.w	856 <iot_image::board::edge::common::run+0x30e>
     69e:	9809      	ldr	r0, [sp, #36]	; 0x24
     6a0:	b2c0      	uxtb	r0, r0
     6a2:	2802      	cmp	r0, #2
     6a4:	bf1c      	itt	ne
     6a6:	9807      	ldrne	r0, [sp, #28]
     6a8:	f010 0001 	andsne.w	r0, r0, #1
     6ac:	f000 80d3 	beq.w	856 <iot_image::board::edge::common::run+0x30e>
     6b0:	9806      	ldr	r0, [sp, #24]
     6b2:	4284      	cmp	r4, r0
     6b4:	f040 80cf 	bne.w	856 <iot_image::board::edge::common::run+0x30e>
     6b8:	aa39      	add	r2, sp, #228	; 0xe4
     6ba:	2500      	movs	r5, #0
     6bc:	2000      	movs	r0, #0
     6be:	5c11      	ldrb	r1, [r2, r0]
     6c0:	3001      	adds	r0, #1
     6c2:	2804      	cmp	r0, #4
     6c4:	440d      	add	r5, r1
     6c6:	d1fa      	bne.n	6be <iot_image::board::edge::common::run+0x176>
     6c8:	f8bd 10e8 	ldrh.w	r1, [sp, #232]	; 0xe8
     6cc:	b2a8      	uxth	r0, r5
     6ce:	f827 5cce 	strh.w	r5, [r7, #-206]
     6d2:	4281      	cmp	r1, r0
     6d4:	f040 82bd 	bne.w	c52 <iot_image::board::edge::common::run+0x70a>
     6d8:	f8cd 80f4 	str.w	r8, [sp, #244]	; 0xf4
     6dc:	4659      	mov	r1, fp
     6de:	e9cd 883b 	strd	r8, r8, [sp, #236]	; 0xec
     6e2:	200a      	movs	r0, #10
     6e4:	f8cd a19c 	str.w	sl, [sp, #412]	; 0x19c
     6e8:	df00      	svc	0
     6ea:	2800      	cmp	r0, #0
     6ec:	f000 82b9 	beq.w	c62 <iot_image::board::edge::common::run+0x71a>
     6f0:	4604      	mov	r4, r0
     6f2:	f64f 7000 	movw	r0, #65280	; 0xff00
     6f6:	f2c0 00ff 	movt	r0, #255	; 0xff
     6fa:	4659      	mov	r1, fp
     6fc:	4030      	ands	r0, r6
     6fe:	9007      	str	r0, [sp, #28]
     700:	f040 002d 	orr.w	r0, r0, #45	; 0x2d
     704:	903b      	str	r0, [sp, #236]	; 0xec
     706:	2600      	movs	r6, #0
     708:	f8cd a19c 	str.w	sl, [sp, #412]	; 0x19c
     70c:	983b      	ldr	r0, [sp, #236]	; 0xec
     70e:	906b      	str	r0, [sp, #428]	; 0x1ac
     710:	2004      	movs	r0, #4
     712:	963d      	str	r6, [sp, #244]	; 0xf4
     714:	e9cd 903b 	strd	r9, r0, [sp, #236]	; 0xec
     718:	df00      	svc	0
     71a:	943b      	str	r4, [sp, #236]	; 0xec
     71c:	2404      	movs	r4, #4
     71e:	963d      	str	r6, [sp, #244]	; 0xf4
     720:	4659      	mov	r1, fp
     722:	983b      	ldr	r0, [sp, #236]	; 0xec
     724:	906b      	str	r0, [sp, #428]	; 0x1ac
     726:	2004      	movs	r0, #4
     728:	e9cd 943b 	strd	r9, r4, [sp, #236]	; 0xec
     72c:	f8cd a19c 	str.w	sl, [sp, #412]	; 0x19c
     730:	df00      	svc	0
     732:	963d      	str	r6, [sp, #244]	; 0xf4
     734:	e9cd 663b 	strd	r6, r6, [sp, #236]	; 0xec
     738:	4659      	mov	r1, fp
     73a:	f8cd a19c 	str.w	sl, [sp, #412]	; 0x19c
     73e:	2007      	movs	r0, #7
     740:	df00      	svc	0
     742:	903b      	str	r0, [sp, #236]	; 0xec
     744:	963d      	str	r6, [sp, #244]	; 0xf4
     746:	4659      	mov	r1, fp
     748:	983b      	ldr	r0, [sp, #236]	; 0xec
     74a:	906b      	str	r0, [sp, #428]	; 0x1ac
     74c:	2004      	movs	r0, #4
     74e:	e9cd 943b 	strd	r9, r4, [sp, #236]	; 0xec
     752:	f8cd a19c 	str.w	sl, [sp, #412]	; 0x19c
     756:	df00      	svc	0
     758:	f025 0003 	bic.w	r0, r5, #3
     75c:	9907      	ldr	r1, [sp, #28]
     75e:	ea41 5080 	orr.w	r0, r1, r0, lsl #22
     762:	4659      	mov	r1, fp
     764:	f040 002c 	orr.w	r0, r0, #44	; 0x2c
     768:	903b      	str	r0, [sp, #236]	; 0xec
     76a:	963d      	str	r6, [sp, #244]	; 0xf4
     76c:	983b      	ldr	r0, [sp, #236]	; 0xec
     76e:	906b      	str	r0, [sp, #428]	; 0x1ac
     770:	2000      	movs	r0, #0
     772:	9007      	str	r0, [sp, #28]
     774:	2004      	movs	r0, #4
     776:	e9cd 943b 	strd	r9, r4, [sp, #236]	; 0xec
     77a:	f8cd a19c 	str.w	sl, [sp, #412]	; 0x19c
     77e:	df00      	svc	0
     780:	e76b      	b.n	65a <iot_image::board::edge::common::run+0x112>
     782:	9809      	ldr	r0, [sp, #36]	; 0x24
     784:	b2c1      	uxtb	r1, r0
     786:	2902      	cmp	r1, #2
     788:	d065      	beq.n	856 <iot_image::board::edge::common::run+0x30e>
     78a:	9807      	ldr	r0, [sp, #28]
     78c:	07c0      	lsls	r0, r0, #31
     78e:	d162      	bne.n	856 <iot_image::board::edge::common::run+0x30e>
     790:	9806      	ldr	r0, [sp, #24]
     792:	4284      	cmp	r4, r0
     794:	bf08      	it	eq
     796:	4561      	cmpeq	r1, ip
     798:	d15d      	bne.n	856 <iot_image::board::edge::common::run+0x30e>
     79a:	9a05      	ldr	r2, [sp, #20]
     79c:	7811      	ldrb	r1, [r2, #0]
     79e:	7850      	ldrb	r0, [r2, #1]
     7a0:	2901      	cmp	r1, #1
     7a2:	f882 8000 	strb.w	r8, [r2]
     7a6:	d104      	bne.n	7b2 <iot_image::board::edge::common::run+0x26a>
     7a8:	9904      	ldr	r1, [sp, #16]
     7aa:	7809      	ldrb	r1, [r1, #0]
     7ac:	4288      	cmp	r0, r1
     7ae:	f000 819e 	beq.w	aee <iot_image::board::edge::common::run+0x5a6>
     7b2:	f64f 7000 	movw	r0, #65280	; 0xff00
     7b6:	21ff      	movs	r1, #255	; 0xff
     7b8:	f2c0 00ff 	movt	r0, #255	; 0xff
     7bc:	f2c0 7100 	movt	r1, #1792	; 0x700
     7c0:	4030      	ands	r0, r6
     7c2:	4408      	add	r0, r1
     7c4:	4659      	mov	r1, fp
     7c6:	f100 7080 	add.w	r0, r0, #16777216	; 0x1000000
     7ca:	903b      	str	r0, [sp, #236]	; 0xec
     7cc:	f8cd 80f4 	str.w	r8, [sp, #244]	; 0xf4
     7d0:	983b      	ldr	r0, [sp, #236]	; 0xec
     7d2:	906b      	str	r0, [sp, #428]	; 0x1ac
     7d4:	2004      	movs	r0, #4
     7d6:	e9cd 903b 	strd	r9, r0, [sp, #236]	; 0xec
     7da:	f8cd a19c 	str.w	sl, [sp, #412]	; 0x19c
     7de:	df00      	svc	0
     7e0:	e73b      	b.n	65a <iot_image::board::edge::common::run+0x112>
     7e2:	9809      	ldr	r0, [sp, #36]	; 0x24
     7e4:	b2c0      	uxtb	r0, r0
     7e6:	2802      	cmp	r0, #2
     7e8:	d135      	bne.n	856 <iot_image::board::edge::common::run+0x30e>
     7ea:	9808      	ldr	r0, [sp, #32]
     7ec:	ab38      	add	r3, sp, #224	; 0xe0
     7ee:	21b0      	movs	r1, #176	; 0xb0
     7f0:	b1c1      	cbz	r1, 824 <iot_image::board::edge::common::run+0x2dc>
     7f2:	f830 2b58 	ldrh.w	r2, [r0], #88
     7f6:	3958      	subs	r1, #88	; 0x58
     7f8:	42a2      	cmp	r2, r4
     7fa:	d1f9      	bne.n	7f0 <iot_image::board::edge::common::run+0x2a8>
     7fc:	f810 1c5a 	ldrb.w	r1, [r0, #-90]
     800:	2901      	cmp	r1, #1
     802:	d10f      	bne.n	824 <iot_image::board::edge::common::run+0x2dc>
     804:	f810 9c59 	ldrb.w	r9, [r0, #-89]
     808:	f1b9 0f7d 	cmp.w	r9, #125	; 0x7d
     80c:	d80a      	bhi.n	824 <iot_image::board::edge::common::run+0x2dc>
     80e:	2500      	movs	r5, #0
     810:	2104      	movs	r1, #4
     812:	f813 2015 	ldrb.w	r2, [r3, r5, lsl #1]
     816:	2a01      	cmp	r2, #1
     818:	f040 818b 	bne.w	b32 <iot_image::board::edge::common::run+0x5ea>
     81c:	3902      	subs	r1, #2
     81e:	f105 0501 	add.w	r5, r5, #1
     822:	d1f6      	bne.n	812 <iot_image::board::edge::common::run+0x2ca>
     824:	f64f 7000 	movw	r0, #65280	; 0xff00
     828:	21ff      	movs	r1, #255	; 0xff
     82a:	f2c0 00ff 	movt	r0, #255	; 0xff
     82e:	f2c0 7100 	movt	r1, #1792	; 0x700
     832:	4030      	ands	r0, r6
     834:	f50d 79d6 	add.w	r9, sp, #428	; 0x1ac
     838:	4308      	orrs	r0, r1
     83a:	903b      	str	r0, [sp, #236]	; 0xec
     83c:	f8cd 80f4 	str.w	r8, [sp, #244]	; 0xf4
     840:	4659      	mov	r1, fp
     842:	983b      	ldr	r0, [sp, #236]	; 0xec
     844:	906b      	str	r0, [sp, #428]	; 0x1ac
     846:	2004      	movs	r0, #4
     848:	903c      	str	r0, [sp, #240]	; 0xf0
     84a:	f8cd 90ec 	str.w	r9, [sp, #236]	; 0xec
     84e:	f8cd a19c 	str.w	sl, [sp, #412]	; 0x19c
     852:	df00      	svc	0
     854:	e701      	b.n	65a <iot_image::board::edge::common::run+0x112>
     856:	2c00      	cmp	r4, #0
     858:	f000 8108 	beq.w	a6c <iot_image::board::edge::common::run+0x524>
     85c:	2a01      	cmp	r2, #1
     85e:	d140      	bne.n	8e2 <iot_image::board::edge::common::run+0x39a>
     860:	f8bd 10dc 	ldrh.w	r1, [sp, #220]	; 0xdc
     864:	f64f 70ff 	movw	r0, #65535	; 0xffff
     868:	22ff      	movs	r2, #255	; 0xff
     86a:	4281      	cmp	r1, r0
     86c:	f000 80ff 	beq.w	a6e <iot_image::board::edge::common::run+0x526>
     870:	3101      	adds	r1, #1
     872:	42a1      	cmp	r1, r4
     874:	bf08      	it	eq
     876:	ebb8 6f56 	cmpeq.w	r8, r6, lsr #25
     87a:	f040 80f8 	bne.w	a6e <iot_image::board::edge::common::run+0x526>
     87e:	a80b      	add	r0, sp, #44	; 0x2c
     880:	2158      	movs	r1, #88	; 0x58
     882:	fb0c 0001 	mla	r0, ip, r1, r0
     886:	f8b0 1052 	ldrh.w	r1, [r0, #82]	; 0x52
     88a:	2900      	cmp	r1, #0
     88c:	f040 80ef 	bne.w	a6e <iot_image::board::edge::common::run+0x526>
     890:	f890 1032 	ldrb.w	r1, [r0, #50]	; 0x32
     894:	2902      	cmp	r1, #2
     896:	bf04      	itt	eq
     898:	f890 1024 	ldrbeq.w	r1, [r0, #36]	; 0x24
     89c:	2900      	cmpeq	r1, #0
     89e:	f040 80e6 	bne.w	a6e <iot_image::board::edge::common::run+0x526>
     8a2:	6a01      	ldr	r1, [r0, #32]
     8a4:	3101      	adds	r1, #1
     8a6:	f000 80e2 	beq.w	a6e <iot_image::board::edge::common::run+0x526>
     8aa:	6b43      	ldr	r3, [r0, #52]	; 0x34
     8ac:	2501      	movs	r5, #1
     8ae:	69c2      	ldr	r2, [r0, #28]
     8b0:	2b00      	cmp	r3, #0
     8b2:	f880 5024 	strb.w	r5, [r0, #36]	; 0x24
     8b6:	6201      	str	r1, [r0, #32]
     8b8:	f8c0 8034 	str.w	r8, [r0, #52]	; 0x34
     8bc:	f000 81d8 	beq.w	c70 <iot_image::board::edge::common::run+0x728>
     8c0:	f883 8000 	strb.w	r8, [r3]
     8c4:	f8a0 8054 	strh.w	r8, [r0, #84]	; 0x54
     8c8:	f8a0 4052 	strh.w	r4, [r0, #82]	; 0x52
     8cc:	e9c0 320e 	strd	r3, r2, [r0, #56]	; 0x38
     8d0:	6401      	str	r1, [r0, #64]	; 0x40
     8d2:	f880 8032 	strb.w	r8, [r0, #50]	; 0x32
     8d6:	8605      	strh	r5, [r0, #48]	; 0x30
     8d8:	e9c0 210a 	strd	r2, r1, [r0, #40]	; 0x28
     8dc:	f8ad 40dc 	strh.w	r4, [sp, #220]	; 0xdc
     8e0:	e102      	b.n	ae8 <iot_image::board::edge::common::run+0x5a0>
     8e2:	9908      	ldr	r1, [sp, #32]
     8e4:	23b0      	movs	r3, #176	; 0xb0
     8e6:	2b00      	cmp	r3, #0
     8e8:	f000 80c0 	beq.w	a6c <iot_image::board::edge::common::run+0x524>
     8ec:	460d      	mov	r5, r1
     8ee:	f101 0058 	add.w	r0, r1, #88	; 0x58
     8f2:	f835 1952 	ldrh.w	r1, [r5], #-82
     8f6:	3b58      	subs	r3, #88	; 0x58
     8f8:	42a1      	cmp	r1, r4
     8fa:	4601      	mov	r1, r0
     8fc:	d1f3      	bne.n	8e6 <iot_image::board::edge::common::run+0x39e>
     8fe:	1e91      	subs	r1, r2, #2
     900:	2904      	cmp	r1, #4
     902:	f200 80b3 	bhi.w	a6c <iot_image::board::edge::common::run+0x524>
     906:	e8df f001 	tbb	[pc, r1]
     90a:	7403      	.short	0x7403
     90c:	00174926 	.word	0x00174926
     910:	0e70      	lsrs	r0, r6, #25
     912:	22ff      	movs	r2, #255	; 0xff
     914:	283e      	cmp	r0, #62	; 0x3e
     916:	f200 80aa 	bhi.w	a6e <iot_image::board::edge::common::run+0x526>
     91a:	f895 0054 	ldrb.w	r0, [r5, #84]	; 0x54
     91e:	07c0      	lsls	r0, r0, #31
     920:	f040 80a5 	bne.w	a6e <iot_image::board::edge::common::run+0x526>
     924:	6ba9      	ldr	r1, [r5, #56]	; 0x38
     926:	2900      	cmp	r1, #0
     928:	f000 80a1 	beq.w	a6e <iot_image::board::edge::common::run+0x526>
     92c:	2001      	movs	r0, #1
     92e:	f881 c000 	strb.w	ip, [r1]
     932:	f885 0054 	strb.w	r0, [r5, #84]	; 0x54
     936:	e071      	b.n	a1c <iot_image::board::edge::common::run+0x4d4>
     938:	f895 0032 	ldrb.w	r0, [r5, #50]	; 0x32
     93c:	2802      	cmp	r0, #2
     93e:	f000 8095 	beq.w	a6c <iot_image::board::edge::common::run+0x524>
     942:	f895 0030 	ldrb.w	r0, [r5, #48]	; 0x30
     946:	f885 8030 	strb.w	r8, [r5, #48]	; 0x30
     94a:	2801      	cmp	r0, #1
     94c:	f040 808e 	bne.w	a6c <iot_image::board::edge::common::run+0x524>
     950:	6b68      	ldr	r0, [r5, #52]	; 0x34
     952:	b9e8      	cbnz	r0, 990 <iot_image::board::edge::common::run+0x448>
     954:	e062      	b.n	a1c <iot_image::board::edge::common::run+0x4d4>
     956:	f105 0244 	add.w	r2, r5, #68	; 0x44
     95a:	ca07      	ldmia	r2, {r0, r1, r2}
     95c:	2800      	cmp	r0, #0
     95e:	f8c5 8044 	str.w	r8, [r5, #68]	; 0x44
     962:	f000 8083 	beq.w	a6c <iot_image::board::edge::common::run+0x524>
     966:	f895 3032 	ldrb.w	r3, [r5, #50]	; 0x32
     96a:	2b02      	cmp	r3, #2
     96c:	f000 8165 	beq.w	c3a <iot_image::board::edge::common::run+0x6f2>
     970:	6aab      	ldr	r3, [r5, #40]	; 0x28
     972:	428b      	cmp	r3, r1
     974:	f040 8161 	bne.w	c3a <iot_image::board::edge::common::run+0x6f2>
     978:	6ae9      	ldr	r1, [r5, #44]	; 0x2c
     97a:	4291      	cmp	r1, r2
     97c:	bf04      	itt	eq
     97e:	6b69      	ldreq	r1, [r5, #52]	; 0x34
     980:	2900      	cmpeq	r1, #0
     982:	f040 815a 	bne.w	c3a <iot_image::board::edge::common::run+0x6f2>
     986:	6368      	str	r0, [r5, #52]	; 0x34
     988:	f895 0030 	ldrb.w	r0, [r5, #48]	; 0x30
     98c:	2800      	cmp	r0, #0
     98e:	d145      	bne.n	a1c <iot_image::board::edge::common::run+0x4d4>
     990:	2002      	movs	r0, #2
     992:	f885 8024 	strb.w	r8, [r5, #36]	; 0x24
     996:	f885 0032 	strb.w	r0, [r5, #50]	; 0x32
     99a:	e03f      	b.n	a1c <iot_image::board::edge::common::run+0x4d4>
     99c:	f895 0054 	ldrb.w	r0, [r5, #84]	; 0x54
     9a0:	2800      	cmp	r0, #0
     9a2:	d063      	beq.n	a6c <iot_image::board::edge::common::run+0x524>
     9a4:	f895 0055 	ldrb.w	r0, [r5, #85]	; 0x55
     9a8:	2800      	cmp	r0, #0
     9aa:	d15f      	bne.n	a6c <iot_image::board::edge::common::run+0x524>
     9ac:	f895 0032 	ldrb.w	r0, [r5, #50]	; 0x32
     9b0:	2802      	cmp	r0, #2
     9b2:	d05b      	beq.n	a6c <iot_image::board::edge::common::run+0x524>
     9b4:	69a8      	ldr	r0, [r5, #24]
     9b6:	2801      	cmp	r0, #1
     9b8:	f200 8148 	bhi.w	c4c <iot_image::board::edge::common::run+0x704>
     9bc:	eb00 0140 	add.w	r1, r0, r0, lsl #1
     9c0:	f855 1021 	ldr.w	r1, [r5, r1, lsl #2]
     9c4:	2900      	cmp	r1, #0
     9c6:	bf18      	it	ne
     9c8:	f1c0 0001 	rsbne	r0, r0, #1
     9cc:	eb00 0040 	add.w	r0, r0, r0, lsl #1
     9d0:	f855 1020 	ldr.w	r1, [r5, r0, lsl #2]
     9d4:	2900      	cmp	r1, #0
     9d6:	d149      	bne.n	a6c <iot_image::board::edge::common::run+0x524>
     9d8:	e9d5 120a 	ldrd	r1, r2, [r5, #40]	; 0x28
     9dc:	eb05 0080 	add.w	r0, r5, r0, lsl #2
     9e0:	2301      	movs	r3, #1
     9e2:	6082      	str	r2, [r0, #8]
     9e4:	e9c0 3100 	strd	r3, r1, [r0]
     9e8:	f885 3055 	strb.w	r3, [r5, #85]	; 0x55
     9ec:	f885 3031 	strb.w	r3, [r5, #49]	; 0x31
     9f0:	e014      	b.n	a1c <iot_image::board::edge::common::run+0x4d4>
     9f2:	f895 0054 	ldrb.w	r0, [r5, #84]	; 0x54
     9f6:	b940      	cbnz	r0, a0a <iot_image::board::edge::common::run+0x4c2>
     9f8:	f895 0032 	ldrb.w	r0, [r5, #50]	; 0x32
     9fc:	22ff      	movs	r2, #255	; 0xff
     9fe:	2802      	cmp	r0, #2
     a00:	d035      	beq.n	a6e <iot_image::board::edge::common::run+0x526>
     a02:	f895 0030 	ldrb.w	r0, [r5, #48]	; 0x30
     a06:	07c0      	lsls	r0, r0, #31
     a08:	d131      	bne.n	a6e <iot_image::board::edge::common::run+0x526>
     a0a:	f105 0238 	add.w	r2, r5, #56	; 0x38
     a0e:	ca07      	ldmia	r2, {r0, r1, r2}
     a10:	f8c5 8038 	str.w	r8, [r5, #56]	; 0x38
     a14:	b350      	cbz	r0, a6c <iot_image::board::edge::common::run+0x524>
     a16:	f105 0344 	add.w	r3, r5, #68	; 0x44
     a1a:	c307      	stmia	r3!, {r0, r1, r2}
     a1c:	69a8      	ldr	r0, [r5, #24]
     a1e:	2801      	cmp	r0, #1
     a20:	f200 8114 	bhi.w	c4c <iot_image::board::edge::common::run+0x704>
     a24:	eb00 0040 	add.w	r0, r0, r0, lsl #1
     a28:	f855 1020 	ldr.w	r1, [r5, r0, lsl #2]
     a2c:	f845 8020 	str.w	r8, [r5, r0, lsl #2]
     a30:	07c9      	lsls	r1, r1, #31
     a32:	d032      	beq.n	a9a <iot_image::board::edge::common::run+0x552>
     a34:	eb05 0080 	add.w	r0, r5, r0, lsl #2
     a38:	e9d0 1301 	ldrd	r1, r3, [r0, #4]
     a3c:	4628      	mov	r0, r5
     a3e:	f810 2f32 	ldrb.w	r2, [r0, #50]!
     a42:	f850 4c1a 	ldr.w	r4, [r0, #-26]
     a46:	2a02      	cmp	r2, #2
     a48:	f1c4 0401 	rsb	r4, r4, #1
     a4c:	f840 4c1a 	str.w	r4, [r0, #-26]
     a50:	d045      	beq.n	ade <iot_image::board::edge::common::run+0x596>
     a52:	6aac      	ldr	r4, [r5, #40]	; 0x28
     a54:	42a1      	cmp	r1, r4
     a56:	bf04      	itt	eq
     a58:	6ae9      	ldreq	r1, [r5, #44]	; 0x2c
     a5a:	428b      	cmpeq	r3, r1
     a5c:	d122      	bne.n	aa4 <iot_image::board::edge::common::run+0x55c>
     a5e:	2101      	movs	r1, #1
     a60:	f885 1032 	strb.w	r1, [r5, #50]	; 0x32
     a64:	f895 1030 	ldrb.w	r1, [r5, #48]	; 0x30
     a68:	bb09      	cbnz	r1, aae <iot_image::board::edge::common::run+0x566>
     a6a:	e02d      	b.n	ac8 <iot_image::board::edge::common::run+0x580>
     a6c:	22ff      	movs	r2, #255	; 0xff
     a6e:	f64f 7000 	movw	r0, #65280	; 0xff00
     a72:	b2d1      	uxtb	r1, r2
     a74:	f2c0 00ff 	movt	r0, #255	; 0xff
     a78:	4030      	ands	r0, r6
     a7a:	ea40 6006 	orr.w	r0, r0, r6, lsl #24
     a7e:	4308      	orrs	r0, r1
     a80:	903b      	str	r0, [sp, #236]	; 0xec
     a82:	f8cd 80f4 	str.w	r8, [sp, #244]	; 0xf4
     a86:	4659      	mov	r1, fp
     a88:	983b      	ldr	r0, [sp, #236]	; 0xec
     a8a:	906b      	str	r0, [sp, #428]	; 0x1ac
     a8c:	2004      	movs	r0, #4
     a8e:	e9cd 903b 	strd	r9, r0, [sp, #236]	; 0xec
     a92:	f8cd a19c 	str.w	sl, [sp, #412]	; 0x19c
     a96:	df00      	svc	0
     a98:	e5df      	b.n	65a <iot_image::board::edge::common::run+0x112>
     a9a:	4628      	mov	r0, r5
     a9c:	f810 2f32 	ldrb.w	r2, [r0, #50]!
     aa0:	2a02      	cmp	r2, #2
     aa2:	d01c      	beq.n	ade <iot_image::board::edge::common::run+0x596>
     aa4:	f895 1030 	ldrb.w	r1, [r5, #48]	; 0x30
     aa8:	b171      	cbz	r1, ac8 <iot_image::board::edge::common::run+0x580>
     aaa:	07d0      	lsls	r0, r2, #31
     aac:	d01c      	beq.n	ae8 <iot_image::board::edge::common::run+0x5a0>
     aae:	6b68      	ldr	r0, [r5, #52]	; 0x34
     ab0:	b1d0      	cbz	r0, ae8 <iot_image::board::edge::common::run+0x5a0>
     ab2:	2102      	movs	r1, #2
     ab4:	f885 8024 	strb.w	r8, [r5, #36]	; 0x24
     ab8:	f885 1032 	strb.w	r1, [r5, #50]	; 0x32
     abc:	2101      	movs	r1, #1
     abe:	7800      	ldrb	r0, [r0, #0]
     ac0:	f885 1050 	strb.w	r1, [r5, #80]	; 0x50
     ac4:	2151      	movs	r1, #81	; 0x51
     ac6:	e005      	b.n	ad4 <iot_image::board::edge::common::run+0x58c>
     ac8:	6b69      	ldr	r1, [r5, #52]	; 0x34
     aca:	b169      	cbz	r1, ae8 <iot_image::board::edge::common::run+0x5a0>
     acc:	2102      	movs	r1, #2
     ace:	7001      	strb	r1, [r0, #0]
     ad0:	2000      	movs	r0, #0
     ad2:	2124      	movs	r1, #36	; 0x24
     ad4:	5468      	strb	r0, [r5, r1]
     ad6:	f895 0032 	ldrb.w	r0, [r5, #50]	; 0x32
     ada:	2802      	cmp	r0, #2
     adc:	d104      	bne.n	ae8 <iot_image::board::edge::common::run+0x5a0>
     ade:	f895 0050 	ldrb.w	r0, [r5, #80]	; 0x50
     ae2:	b908      	cbnz	r0, ae8 <iot_image::board::edge::common::run+0x5a0>
     ae4:	f8a5 8052 	strh.w	r8, [r5, #82]	; 0x52
     ae8:	f046 0280 	orr.w	r2, r6, #128	; 0x80
     aec:	e7bf      	b.n	a6e <iot_image::board::edge::common::run+0x526>
     aee:	9802      	ldr	r0, [sp, #8]
     af0:	f64f 7100 	movw	r1, #65280	; 0xff00
     af4:	9c09      	ldr	r4, [sp, #36]	; 0x24
     af6:	f2c0 01ff 	movt	r1, #255	; 0xff
     afa:	4031      	ands	r1, r6
     afc:	4060      	eors	r0, r4
     afe:	07c0      	lsls	r0, r0, #31
     b00:	4620      	mov	r0, r4
     b02:	bf18      	it	ne
     b04:	f040 0002 	orrne.w	r0, r0, #2
     b08:	ea41 6000 	orr.w	r0, r1, r0, lsl #24
     b0c:	4659      	mov	r1, fp
     b0e:	f040 002e 	orr.w	r0, r0, #46	; 0x2e
     b12:	903b      	str	r0, [sp, #236]	; 0xec
     b14:	f8cd 80f4 	str.w	r8, [sp, #244]	; 0xf4
     b18:	983b      	ldr	r0, [sp, #236]	; 0xec
     b1a:	906b      	str	r0, [sp, #428]	; 0x1ac
     b1c:	2004      	movs	r0, #4
     b1e:	e9cd 903b 	strd	r9, r0, [sp, #236]	; 0xec
     b22:	f8cd a19c 	str.w	sl, [sp, #412]	; 0x19c
     b26:	df00      	svc	0
     b28:	9402      	str	r4, [sp, #8]
     b2a:	2002      	movs	r0, #2
     b2c:	9b07      	ldr	r3, [sp, #28]
     b2e:	9009      	str	r0, [sp, #36]	; 0x24
     b30:	e592      	b.n	658 <iot_image::board::edge::common::run+0x110>
     b32:	2101      	movs	r1, #1
     b34:	aa39      	add	r2, sp, #228	; 0xe4
     b36:	f803 1015 	strb.w	r1, [r3, r5, lsl #1]
     b3a:	f1b9 0f4f 	cmp.w	r9, #79	; 0x4f
     b3e:	9903      	ldr	r1, [sp, #12]
     b40:	f820 8c58 	strh.w	r8, [r0, #-88]
     b44:	f800 8c5a 	strb.w	r8, [r0, #-90]
     b48:	eb03 0045 	add.w	r0, r3, r5, lsl #1
     b4c:	f812 c001 	ldrb.w	ip, [r2, r1]
     b50:	f880 9001 	strb.w	r9, [r0, #1]
     b54:	f8bd 00e8 	ldrh.w	r0, [sp, #232]	; 0xe8
     b58:	f802 9001 	strb.w	r9, [r2, r1]
     b5c:	eba0 000c 	sub.w	r0, r0, ip
     b60:	4448      	add	r0, r9
     b62:	f8ad 00e8 	strh.w	r0, [sp, #232]	; 0xe8
     b66:	f04f 0000 	mov.w	r0, #0
     b6a:	bf88      	it	hi
     b6c:	2001      	movhi	r0, #1
     b6e:	9007      	str	r0, [sp, #28]
     b70:	1c48      	adds	r0, r1, #1
     b72:	f1b9 0f4f 	cmp.w	r9, #79	; 0x4f
     b76:	f000 0003 	and.w	r0, r0, #3
     b7a:	9003      	str	r0, [sp, #12]
     b7c:	d931      	bls.n	be2 <iot_image::board::edge::common::run+0x69a>
     b7e:	f64f 7000 	movw	r0, #65280	; 0xff00
     b82:	e9cd 883c 	strd	r8, r8, [sp, #240]	; 0xf0
     b86:	f2c0 00ff 	movt	r0, #255	; 0xff
     b8a:	4006      	ands	r6, r0
     b8c:	f046 0009 	orr.w	r0, r6, #9
     b90:	903b      	str	r0, [sp, #236]	; 0xec
     b92:	f8cd a19c 	str.w	sl, [sp, #412]	; 0x19c
     b96:	4659      	mov	r1, fp
     b98:	2001      	movs	r0, #1
     b9a:	df00      	svc	0
     b9c:	9009      	str	r0, [sp, #36]	; 0x24
     b9e:	ea46 6009 	orr.w	r0, r6, r9, lsl #24
     ba2:	2604      	movs	r6, #4
     ba4:	f040 0029 	orr.w	r0, r0, #41	; 0x29
     ba8:	903b      	str	r0, [sp, #236]	; 0xec
     baa:	f8cd 80f4 	str.w	r8, [sp, #244]	; 0xf4
     bae:	f50d 79d6 	add.w	r9, sp, #428	; 0x1ac
     bb2:	983b      	ldr	r0, [sp, #236]	; 0xec
     bb4:	4659      	mov	r1, fp
     bb6:	906b      	str	r0, [sp, #428]	; 0x1ac
     bb8:	2004      	movs	r0, #4
     bba:	963c      	str	r6, [sp, #240]	; 0xf0
     bbc:	f8cd 90ec 	str.w	r9, [sp, #236]	; 0xec
     bc0:	f8cd a19c 	str.w	sl, [sp, #412]	; 0x19c
     bc4:	df00      	svc	0
     bc6:	9809      	ldr	r0, [sp, #36]	; 0x24
     bc8:	4659      	mov	r1, fp
     bca:	903b      	str	r0, [sp, #236]	; 0xec
     bcc:	f8cd 80f4 	str.w	r8, [sp, #244]	; 0xf4
     bd0:	983b      	ldr	r0, [sp, #236]	; 0xec
     bd2:	906b      	str	r0, [sp, #428]	; 0x1ac
     bd4:	2004      	movs	r0, #4
     bd6:	e9cd 963b 	strd	r9, r6, [sp, #236]	; 0xec
     bda:	f8cd a19c 	str.w	sl, [sp, #412]	; 0x19c
     bde:	df00      	svc	0
     be0:	e025      	b.n	c2e <iot_image::board::edge::common::run+0x6e6>
     be2:	f64f 7000 	movw	r0, #65280	; 0xff00
     be6:	4659      	mov	r1, fp
     be8:	f2c0 00ff 	movt	r0, #255	; 0xff
     bec:	4006      	ands	r6, r0
     bee:	ea46 6009 	orr.w	r0, r6, r9, lsl #24
     bf2:	f50d 79d6 	add.w	r9, sp, #428	; 0x1ac
     bf6:	f040 0029 	orr.w	r0, r0, #41	; 0x29
     bfa:	903b      	str	r0, [sp, #236]	; 0xec
     bfc:	f8cd 80f4 	str.w	r8, [sp, #244]	; 0xf4
     c00:	983b      	ldr	r0, [sp, #236]	; 0xec
     c02:	906b      	str	r0, [sp, #428]	; 0x1ac
     c04:	2004      	movs	r0, #4
     c06:	903c      	str	r0, [sp, #240]	; 0xf0
     c08:	f8cd 90ec 	str.w	r9, [sp, #236]	; 0xec
     c0c:	f8cd a19c 	str.w	sl, [sp, #412]	; 0x19c
     c10:	df00      	svc	0
     c12:	f046 002a 	orr.w	r0, r6, #42	; 0x2a
     c16:	903b      	str	r0, [sp, #236]	; 0xec
     c18:	f8cd 80f4 	str.w	r8, [sp, #244]	; 0xf4
     c1c:	4659      	mov	r1, fp
     c1e:	983b      	ldr	r0, [sp, #236]	; 0xec
     c20:	906b      	str	r0, [sp, #428]	; 0x1ac
     c22:	2004      	movs	r0, #4
     c24:	e9cd 903b 	strd	r9, r0, [sp, #236]	; 0xec
     c28:	f8cd a19c 	str.w	sl, [sp, #412]	; 0x19c
     c2c:	df00      	svc	0
     c2e:	9b07      	ldr	r3, [sp, #28]
     c30:	a838      	add	r0, sp, #224	; 0xe0
     c32:	9309      	str	r3, [sp, #36]	; 0x24
     c34:	a939      	add	r1, sp, #228	; 0xe4
     c36:	9406      	str	r4, [sp, #24]
     c38:	e505      	b.n	646 <iot_image::board::edge::common::run+0xfe>
     c3a:	f640 708a 	movw	r0, #3978	; 0xf8a
     c3e:	2109      	movs	r1, #9
     c40:	f2c0 0000 	movt	r0, #0
     c44:	f000 f84f 	bl	ce6 <core::option::expect_failed>
     c48:	f000 f844 	bl	cd4 <core::option::unwrap_failed>
     c4c:	2102      	movs	r1, #2
     c4e:	f000 f835 	bl	cbc <core::panicking::panic_bounds_check>
     c52:	2000      	movs	r0, #0
     c54:	f1a7 01ce 	sub.w	r1, r7, #206	; 0xce
     c58:	903b      	str	r0, [sp, #236]	; 0xec
     c5a:	a83a      	add	r0, sp, #232	; 0xe8
     c5c:	aa3b      	add	r2, sp, #236	; 0xec
     c5e:	f7ff fa3f 	bl	e0 <core::panicking::assert_failed>
     c62:	f241 0013 	movw	r0, #4115	; 0x1013
     c66:	211e      	movs	r1, #30
     c68:	f2c0 0000 	movt	r0, #0
     c6c:	f000 f83b 	bl	ce6 <core::option::expect_failed>
     c70:	f640 7093 	movw	r0, #3987	; 0xf93
     c74:	211e      	movs	r1, #30
     c76:	f2c0 0000 	movt	r0, #0
     c7a:	f000 f834 	bl	ce6 <core::option::expect_failed>
