     5cc:	b580      	push	{r7, lr}
     5ce:	466f      	mov	r7, sp
     5d0:	b0d2      	sub	sp, #328	; 0x148
     5d2:	f10d 0bc0 	add.w	fp, sp, #192	; 0xc0
     5d6:	f10d 052e 	add.w	r5, sp, #46	; 0x2e
     5da:	f04f 0900 	mov.w	r9, #0
     5de:	4658      	mov	r0, fp
     5e0:	4629      	mov	r1, r5
     5e2:	f8ad 902e 	strh.w	r9, [sp, #46]	; 0x2e
     5e6:	f7ff fd7b 	bl	e0 <tt_control::Lane<Q>::new>
     5ea:	f10b 0040 	add.w	r0, fp, #64	; 0x40
     5ee:	1c69      	adds	r1, r5, #1
     5f0:	f7ff fd76 	bl	e0 <tt_control::Lane<Q>::new>
     5f4:	ac0c      	add	r4, sp, #48	; 0x30
     5f6:	4659      	mov	r1, fp
     5f8:	2280      	movs	r2, #128	; 0x80
     5fa:	4620      	mov	r0, r4
     5fc:	f000 fbc6 	bl	d8c <__aeabi_memcpy4>
     600:	2200      	movs	r2, #0
     602:	f104 083a 	add.w	r8, r4, #58	; 0x3a
     606:	9205      	str	r2, [sp, #20]
     608:	2202      	movs	r2, #2
     60a:	a82d      	add	r0, sp, #180	; 0xb4
     60c:	f50d 7aa2 	add.w	sl, sp, #324	; 0x144
     610:	a92e      	add	r1, sp, #184	; 0xb8
     612:	920a      	str	r2, [sp, #40]	; 0x28
     614:	2200      	movs	r2, #0
     616:	f8ad 90b0 	strh.w	r9, [sp, #176]	; 0xb0
     61a:	e9cd 992d 	strd	r9, r9, [sp, #180]	; 0xb4
     61e:	f8ad 90bc 	strh.w	r9, [sp, #188]	; 0xbc
     622:	9208      	str	r2, [sp, #32]
     624:	9203      	str	r2, [sp, #12]
     626:	9201      	str	r2, [sp, #4]
     628:	f8cd 801c 	str.w	r8, [sp, #28]
     62c:	eb00 0046 	add.w	r0, r0, r6, lsl #1
     630:	9006      	str	r0, [sp, #24]
     632:	9805      	ldr	r0, [sp, #20]
     634:	f020 0003 	bic.w	r0, r0, #3
     638:	0580      	lsls	r0, r0, #22
     63a:	9002      	str	r0, [sp, #8]
     63c:	9803      	ldr	r0, [sp, #12]
     63e:	3801      	subs	r0, #1
     640:	f000 0003 	and.w	r0, r0, #3
     644:	4408      	add	r0, r1
     646:	9004      	str	r0, [sp, #16]
     648:	9309      	str	r3, [sp, #36]	; 0x24
     64a:	f8cd 90c8 	str.w	r9, [sp, #200]	; 0xc8
     64e:	4651      	mov	r1, sl
     650:	e9cd 9930 	strd	r9, r9, [sp, #192]	; 0xc0
     654:	2003      	movs	r0, #3
     656:	f8cd b144 	str.w	fp, [sp, #324]	; 0x144
     65a:	df00      	svc	0
     65c:	2800      	cmp	r0, #0
     65e:	d0f4      	beq.n	64a <iot_image::board::edge::common::run+0x7e>
     660:	4605      	mov	r5, r0
     662:	f44f 407f 	mov.w	r0, #65280	; 0xff00
     666:	ea00 2015 	and.w	r0, r0, r5, lsr #8
     66a:	b2a9      	uxth	r1, r5
     66c:	ea40 2411 	orr.w	r4, r0, r1, lsr #8
     670:	b2ea      	uxtb	r2, r5
     672:	ea4f 6c15 	mov.w	ip, r5, lsr #24
     676:	2a07      	cmp	r2, #7
     678:	f000 80ab 	beq.w	7d2 <iot_image::board::edge::common::run+0x206>
     67c:	2a08      	cmp	r2, #8
     67e:	f000 8076 	beq.w	76e <iot_image::board::edge::common::run+0x1a2>
     682:	2a09      	cmp	r2, #9
     684:	bf08      	it	eq
     686:	ebb9 6f15 	cmpeq.w	r9, r5, lsr #24
     68a:	f040 80dd 	bne.w	848 <iot_image::board::edge::common::run+0x27c>
     68e:	980a      	ldr	r0, [sp, #40]	; 0x28
     690:	b2c0      	uxtb	r0, r0
     692:	2802      	cmp	r0, #2
     694:	bf1c      	itt	ne
     696:	9809      	ldrne	r0, [sp, #36]	; 0x24
     698:	f010 0001 	andsne.w	r0, r0, #1
     69c:	f000 80d4 	beq.w	848 <iot_image::board::edge::common::run+0x27c>
     6a0:	9808      	ldr	r0, [sp, #32]
     6a2:	4284      	cmp	r4, r0
     6a4:	f040 80d0 	bne.w	848 <iot_image::board::edge::common::run+0x27c>
     6a8:	ab2e      	add	r3, sp, #184	; 0xb8
     6aa:	2000      	movs	r0, #0
     6ac:	2100      	movs	r1, #0
     6ae:	5c5a      	ldrb	r2, [r3, r1]
     6b0:	3101      	adds	r1, #1
     6b2:	2904      	cmp	r1, #4
     6b4:	4410      	add	r0, r2
     6b6:	d1fa      	bne.n	6ae <iot_image::board::edge::common::run+0xe2>
     6b8:	9905      	ldr	r1, [sp, #20]
     6ba:	f827 0c8a 	strh.w	r0, [r7, #-138]
     6be:	b280      	uxth	r0, r0
     6c0:	b289      	uxth	r1, r1
     6c2:	4281      	cmp	r1, r0
     6c4:	f040 82be 	bne.w	c44 <iot_image::board::edge::common::run+0x678>
     6c8:	f8cd 90c8 	str.w	r9, [sp, #200]	; 0xc8
     6cc:	4651      	mov	r1, sl
     6ce:	e9cd 9930 	strd	r9, r9, [sp, #192]	; 0xc0
     6d2:	200a      	movs	r0, #10
     6d4:	f8cd b144 	str.w	fp, [sp, #324]	; 0x144
     6d8:	df00      	svc	0
     6da:	2800      	cmp	r0, #0
     6dc:	f000 82ba 	beq.w	c54 <iot_image::board::edge::common::run+0x688>
     6e0:	4604      	mov	r4, r0
     6e2:	f64f 7000 	movw	r0, #65280	; 0xff00
     6e6:	f2c0 00ff 	movt	r0, #255	; 0xff
     6ea:	ae50      	add	r6, sp, #320	; 0x140
     6ec:	4028      	ands	r0, r5
     6ee:	9009      	str	r0, [sp, #36]	; 0x24
     6f0:	f040 002d 	orr.w	r0, r0, #45	; 0x2d
     6f4:	9030      	str	r0, [sp, #192]	; 0xc0
     6f6:	2500      	movs	r5, #0
     6f8:	f8cd b144 	str.w	fp, [sp, #324]	; 0x144
     6fc:	9830      	ldr	r0, [sp, #192]	; 0xc0
     6fe:	4651      	mov	r1, sl
     700:	9050      	str	r0, [sp, #320]	; 0x140
     702:	2004      	movs	r0, #4
     704:	9532      	str	r5, [sp, #200]	; 0xc8
     706:	9031      	str	r0, [sp, #196]	; 0xc4
     708:	9630      	str	r6, [sp, #192]	; 0xc0
     70a:	df00      	svc	0
     70c:	9430      	str	r4, [sp, #192]	; 0xc0
     70e:	2404      	movs	r4, #4
     710:	9532      	str	r5, [sp, #200]	; 0xc8
     712:	4651      	mov	r1, sl
     714:	9830      	ldr	r0, [sp, #192]	; 0xc0
     716:	9050      	str	r0, [sp, #320]	; 0x140
     718:	2004      	movs	r0, #4
     71a:	e9cd 6430 	strd	r6, r4, [sp, #192]	; 0xc0
     71e:	f8cd b144 	str.w	fp, [sp, #324]	; 0x144
     722:	df00      	svc	0
     724:	9532      	str	r5, [sp, #200]	; 0xc8
     726:	e9cd 5530 	strd	r5, r5, [sp, #192]	; 0xc0
     72a:	4651      	mov	r1, sl
     72c:	f8cd b144 	str.w	fp, [sp, #324]	; 0x144
     730:	2007      	movs	r0, #7
     732:	df00      	svc	0
     734:	9030      	str	r0, [sp, #192]	; 0xc0
     736:	9532      	str	r5, [sp, #200]	; 0xc8
     738:	4651      	mov	r1, sl
     73a:	9830      	ldr	r0, [sp, #192]	; 0xc0
     73c:	e9cd 0b50 	strd	r0, fp, [sp, #320]	; 0x140
     740:	2004      	movs	r0, #4
     742:	e9cd 6430 	strd	r6, r4, [sp, #192]	; 0xc0
     746:	df00      	svc	0
     748:	9802      	ldr	r0, [sp, #8]
     74a:	9909      	ldr	r1, [sp, #36]	; 0x24
     74c:	4308      	orrs	r0, r1
     74e:	4651      	mov	r1, sl
     750:	f040 002c 	orr.w	r0, r0, #44	; 0x2c
     754:	9030      	str	r0, [sp, #192]	; 0xc0
     756:	9532      	str	r5, [sp, #200]	; 0xc8
     758:	9830      	ldr	r0, [sp, #192]	; 0xc0
     75a:	9050      	str	r0, [sp, #320]	; 0x140
     75c:	2000      	movs	r0, #0
     75e:	9009      	str	r0, [sp, #36]	; 0x24
     760:	2004      	movs	r0, #4
     762:	e9cd 6430 	strd	r6, r4, [sp, #192]	; 0xc0
     766:	f8cd b144 	str.w	fp, [sp, #324]	; 0x144
     76a:	df00      	svc	0
     76c:	e76d      	b.n	64a <iot_image::board::edge::common::run+0x7e>
     76e:	980a      	ldr	r0, [sp, #40]	; 0x28
     770:	b2c1      	uxtb	r1, r0
     772:	2902      	cmp	r1, #2
     774:	d068      	beq.n	848 <iot_image::board::edge::common::run+0x27c>
     776:	9809      	ldr	r0, [sp, #36]	; 0x24
     778:	07c0      	lsls	r0, r0, #31
     77a:	d165      	bne.n	848 <iot_image::board::edge::common::run+0x27c>
     77c:	9808      	ldr	r0, [sp, #32]
     77e:	4284      	cmp	r4, r0
     780:	bf08      	it	eq
     782:	4561      	cmpeq	r1, ip
     784:	d160      	bne.n	848 <iot_image::board::edge::common::run+0x27c>
     786:	9a06      	ldr	r2, [sp, #24]
     788:	7811      	ldrb	r1, [r2, #0]
     78a:	7850      	ldrb	r0, [r2, #1]
     78c:	2901      	cmp	r1, #1
     78e:	f882 9000 	strb.w	r9, [r2]
     792:	d104      	bne.n	79e <iot_image::board::edge::common::run+0x1d2>
     794:	9904      	ldr	r1, [sp, #16]
     796:	7809      	ldrb	r1, [r1, #0]
     798:	4288      	cmp	r0, r1
     79a:	f000 819f 	beq.w	adc <iot_image::board::edge::common::run+0x510>
     79e:	f64f 7000 	movw	r0, #65280	; 0xff00
     7a2:	21ff      	movs	r1, #255	; 0xff
     7a4:	f2c0 00ff 	movt	r0, #255	; 0xff
     7a8:	f2c0 7100 	movt	r1, #1792	; 0x700
     7ac:	4028      	ands	r0, r5
     7ae:	4408      	add	r0, r1
     7b0:	4651      	mov	r1, sl
     7b2:	f100 7080 	add.w	r0, r0, #16777216	; 0x1000000
     7b6:	9030      	str	r0, [sp, #192]	; 0xc0
     7b8:	f8cd 90c8 	str.w	r9, [sp, #200]	; 0xc8
     7bc:	9830      	ldr	r0, [sp, #192]	; 0xc0
     7be:	9050      	str	r0, [sp, #320]	; 0x140
     7c0:	2004      	movs	r0, #4
     7c2:	9031      	str	r0, [sp, #196]	; 0xc4
     7c4:	a850      	add	r0, sp, #320	; 0x140
     7c6:	9030      	str	r0, [sp, #192]	; 0xc0
     7c8:	2004      	movs	r0, #4
     7ca:	f8cd b144 	str.w	fp, [sp, #324]	; 0x144
     7ce:	df00      	svc	0
     7d0:	e73b      	b.n	64a <iot_image::board::edge::common::run+0x7e>
     7d2:	980a      	ldr	r0, [sp, #40]	; 0x28
     7d4:	b2c0      	uxtb	r0, r0
     7d6:	2802      	cmp	r0, #2
     7d8:	d136      	bne.n	848 <iot_image::board::edge::common::run+0x27c>
     7da:	ab2d      	add	r3, sp, #180	; 0xb4
     7dc:	2180      	movs	r1, #128	; 0x80
     7de:	4640      	mov	r0, r8
     7e0:	b1c1      	cbz	r1, 814 <iot_image::board::edge::common::run+0x248>
     7e2:	f830 2b40 	ldrh.w	r2, [r0], #64
     7e6:	3940      	subs	r1, #64	; 0x40
     7e8:	42a2      	cmp	r2, r4
     7ea:	d1f9      	bne.n	7e0 <iot_image::board::edge::common::run+0x214>
     7ec:	f810 1c42 	ldrb.w	r1, [r0, #-66]
     7f0:	2901      	cmp	r1, #1
     7f2:	d10f      	bne.n	814 <iot_image::board::edge::common::run+0x248>
     7f4:	f810 8c41 	ldrb.w	r8, [r0, #-65]
     7f8:	f1b8 0f7d 	cmp.w	r8, #125	; 0x7d
     7fc:	d80a      	bhi.n	814 <iot_image::board::edge::common::run+0x248>
     7fe:	2600      	movs	r6, #0
     800:	2104      	movs	r1, #4
     802:	f813 2016 	ldrb.w	r2, [r3, r6, lsl #1]
     806:	2a01      	cmp	r2, #1
     808:	f040 818c 	bne.w	b24 <iot_image::board::edge::common::run+0x558>
     80c:	3902      	subs	r1, #2
     80e:	f106 0601 	add.w	r6, r6, #1
     812:	d1f6      	bne.n	802 <iot_image::board::edge::common::run+0x236>
     814:	f64f 7000 	movw	r0, #65280	; 0xff00
     818:	21ff      	movs	r1, #255	; 0xff
     81a:	f2c0 00ff 	movt	r0, #255	; 0xff
     81e:	f2c0 7100 	movt	r1, #1792	; 0x700
     822:	4028      	ands	r0, r5
     824:	4308      	orrs	r0, r1
     826:	9030      	str	r0, [sp, #192]	; 0xc0
     828:	f8cd 90c8 	str.w	r9, [sp, #200]	; 0xc8
     82c:	4651      	mov	r1, sl
     82e:	9830      	ldr	r0, [sp, #192]	; 0xc0
     830:	9050      	str	r0, [sp, #320]	; 0x140
     832:	2004      	movs	r0, #4
     834:	9031      	str	r0, [sp, #196]	; 0xc4
     836:	a850      	add	r0, sp, #320	; 0x140
     838:	9030      	str	r0, [sp, #192]	; 0xc0
     83a:	2004      	movs	r0, #4
     83c:	f8cd b144 	str.w	fp, [sp, #324]	; 0x144
     840:	df00      	svc	0
     842:	f8dd 801c 	ldr.w	r8, [sp, #28]
     846:	e700      	b.n	64a <iot_image::board::edge::common::run+0x7e>
     848:	2c00      	cmp	r4, #0
     84a:	f000 80c6 	beq.w	9da <iot_image::board::edge::common::run+0x40e>
     84e:	2a01      	cmp	r2, #1
     850:	d13c      	bne.n	8cc <iot_image::board::edge::common::run+0x300>
     852:	f8bd 10b0 	ldrh.w	r1, [sp, #176]	; 0xb0
     856:	f64f 70ff 	movw	r0, #65535	; 0xffff
     85a:	22ff      	movs	r2, #255	; 0xff
     85c:	4281      	cmp	r1, r0
     85e:	f000 80bd 	beq.w	9dc <iot_image::board::edge::common::run+0x410>
     862:	3101      	adds	r1, #1
     864:	42a1      	cmp	r1, r4
     866:	bf08      	it	eq
     868:	ebb9 6f55 	cmpeq.w	r9, r5, lsr #25
     86c:	f040 80b6 	bne.w	9dc <iot_image::board::edge::common::run+0x410>
     870:	a80c      	add	r0, sp, #48	; 0x30
     872:	eb00 108c 	add.w	r0, r0, ip, lsl #6
     876:	8f41      	ldrh	r1, [r0, #58]	; 0x3a
     878:	2900      	cmp	r1, #0
     87a:	f040 80af 	bne.w	9dc <iot_image::board::edge::common::run+0x410>
     87e:	f890 1034 	ldrb.w	r1, [r0, #52]	; 0x34
     882:	2902      	cmp	r1, #2
     884:	bf04      	itt	eq
     886:	f890 1030 	ldrbeq.w	r1, [r0, #48]	; 0x30
     88a:	2900      	cmpeq	r1, #0
     88c:	f040 80a6 	bne.w	9dc <iot_image::board::edge::common::run+0x410>
     890:	6ac1      	ldr	r1, [r0, #44]	; 0x2c
     892:	3101      	adds	r1, #1
     894:	f000 80a2 	beq.w	9dc <iot_image::board::edge::common::run+0x410>
     898:	6902      	ldr	r2, [r0, #16]
     89a:	2601      	movs	r6, #1
     89c:	6a83      	ldr	r3, [r0, #40]	; 0x28
     89e:	2a00      	cmp	r2, #0
     8a0:	f880 6030 	strb.w	r6, [r0, #48]	; 0x30
     8a4:	62c1      	str	r1, [r0, #44]	; 0x2c
     8a6:	f8c0 9010 	str.w	r9, [r0, #16]
     8aa:	f000 81da 	beq.w	c62 <iot_image::board::edge::common::run+0x696>
     8ae:	f882 9000 	strb.w	r9, [r2]
     8b2:	e9c0 6100 	strd	r6, r1, [r0]
     8b6:	f880 9036 	strb.w	r9, [r0, #54]	; 0x36
     8ba:	8686      	strh	r6, [r0, #52]	; 0x34
     8bc:	f8a0 903c 	strh.w	r9, [r0, #60]	; 0x3c
     8c0:	8744      	strh	r4, [r0, #58]	; 0x3a
     8c2:	e9c0 3202 	strd	r3, r2, [r0, #8]
     8c6:	f8ad 40b0 	strh.w	r4, [sp, #176]	; 0xb0
     8ca:	e0fa      	b.n	ac2 <iot_image::board::edge::common::run+0x4f6>
     8cc:	2380      	movs	r3, #128	; 0x80
     8ce:	4641      	mov	r1, r8
     8d0:	2b00      	cmp	r3, #0
     8d2:	f000 8082 	beq.w	9da <iot_image::board::edge::common::run+0x40e>
     8d6:	460e      	mov	r6, r1
     8d8:	f101 0040 	add.w	r0, r1, #64	; 0x40
     8dc:	f836 193a 	ldrh.w	r1, [r6], #-58
     8e0:	3b40      	subs	r3, #64	; 0x40
     8e2:	42a1      	cmp	r1, r4
     8e4:	4601      	mov	r1, r0
     8e6:	d1f3      	bne.n	8d0 <iot_image::board::edge::common::run+0x304>
     8e8:	1e91      	subs	r1, r2, #2
     8ea:	2904      	cmp	r1, #4
     8ec:	f200 8075 	bhi.w	9da <iot_image::board::edge::common::run+0x40e>
     8f0:	e8df f001 	tbb	[pc, r1]
     8f4:	40276d03 	.word	0x40276d03
     8f8:	0015      	.short	0x0015
     8fa:	0e68      	lsrs	r0, r5, #25
     8fc:	22ff      	movs	r2, #255	; 0xff
     8fe:	283e      	cmp	r0, #62	; 0x3e
     900:	d86c      	bhi.n	9dc <iot_image::board::edge::common::run+0x410>
     902:	f896 003c 	ldrb.w	r0, [r6, #60]	; 0x3c
     906:	07c0      	lsls	r0, r0, #31
     908:	bf04      	itt	eq
     90a:	6830      	ldreq	r0, [r6, #0]
     90c:	2801      	cmpeq	r0, #1
     90e:	d165      	bne.n	9dc <iot_image::board::edge::common::run+0x410>
     910:	68f0      	ldr	r0, [r6, #12]
     912:	f880 c000 	strb.w	ip, [r0]
     916:	2001      	movs	r0, #1
     918:	f886 003c 	strb.w	r0, [r6, #60]	; 0x3c
     91c:	e082      	b.n	a24 <iot_image::board::edge::common::run+0x458>
     91e:	f896 0034 	ldrb.w	r0, [r6, #52]	; 0x34
     922:	2802      	cmp	r0, #2
     924:	bf1c      	itt	ne
     926:	f886 9034 	strbne.w	r9, [r6, #52]	; 0x34
     92a:	ea5f 70c0 	movsne.w	r0, r0, lsl #31
     92e:	d054      	beq.n	9da <iot_image::board::edge::common::run+0x40e>
     930:	6930      	ldr	r0, [r6, #16]
     932:	2800      	cmp	r0, #0
     934:	d076      	beq.n	a24 <iot_image::board::edge::common::run+0x458>
     936:	2002      	movs	r0, #2
     938:	f886 9030 	strb.w	r9, [r6, #48]	; 0x30
     93c:	f886 0034 	strb.w	r0, [r6, #52]	; 0x34
     940:	e070      	b.n	a24 <iot_image::board::edge::common::run+0x458>
     942:	6830      	ldr	r0, [r6, #0]
     944:	2802      	cmp	r0, #2
     946:	d148      	bne.n	9da <iot_image::board::edge::common::run+0x40e>
     948:	f896 1030 	ldrb.w	r1, [r6, #48]	; 0x30
     94c:	6870      	ldr	r0, [r6, #4]
     94e:	2901      	cmp	r1, #1
     950:	f8c6 9000 	str.w	r9, [r6]
     954:	d10b      	bne.n	96e <iot_image::board::edge::common::run+0x3a2>
     956:	6af1      	ldr	r1, [r6, #44]	; 0x2c
     958:	b149      	cbz	r1, 96e <iot_image::board::edge::common::run+0x3a2>
     95a:	4281      	cmp	r1, r0
     95c:	d107      	bne.n	96e <iot_image::board::edge::common::run+0x3a2>
     95e:	68b1      	ldr	r1, [r6, #8]
     960:	6ab2      	ldr	r2, [r6, #40]	; 0x28
     962:	428a      	cmp	r2, r1
     964:	bf04      	itt	eq
     966:	6931      	ldreq	r1, [r6, #16]
     968:	2900      	cmpeq	r1, #0
     96a:	f000 80ad 	beq.w	ac8 <iot_image::board::edge::common::run+0x4fc>
     96e:	2800      	cmp	r0, #0
     970:	d058      	beq.n	a24 <iot_image::board::edge::common::run+0x458>
     972:	e160      	b.n	c36 <iot_image::board::edge::common::run+0x66a>
     974:	f896 003c 	ldrb.w	r0, [r6, #60]	; 0x3c
     978:	b378      	cbz	r0, 9da <iot_image::board::edge::common::run+0x40e>
     97a:	f896 003d 	ldrb.w	r0, [r6, #61]	; 0x3d
     97e:	bb60      	cbnz	r0, 9da <iot_image::board::edge::common::run+0x40e>
     980:	f896 0034 	ldrb.w	r0, [r6, #52]	; 0x34
     984:	2802      	cmp	r0, #2
     986:	d028      	beq.n	9da <iot_image::board::edge::common::run+0x40e>
     988:	f896 0030 	ldrb.w	r0, [r6, #48]	; 0x30
     98c:	2801      	cmp	r0, #1
     98e:	f040 8150 	bne.w	c32 <iot_image::board::edge::common::run+0x666>
     992:	6af2      	ldr	r2, [r6, #44]	; 0x2c
     994:	2a00      	cmp	r2, #0
     996:	f000 814c 	beq.w	c32 <iot_image::board::edge::common::run+0x666>
     99a:	6a70      	ldr	r0, [r6, #36]	; 0x24
     99c:	2801      	cmp	r0, #1
     99e:	f200 8145 	bhi.w	c2c <iot_image::board::edge::common::run+0x660>
     9a2:	f106 0114 	add.w	r1, r6, #20
     9a6:	f851 3030 	ldr.w	r3, [r1, r0, lsl #3]
     9aa:	2b00      	cmp	r3, #0
     9ac:	bf18      	it	ne
     9ae:	f1c0 0001 	rsbne	r0, r0, #1
     9b2:	f851 3030 	ldr.w	r3, [r1, r0, lsl #3]
     9b6:	b983      	cbnz	r3, 9da <iot_image::board::edge::common::run+0x40e>
     9b8:	6ab3      	ldr	r3, [r6, #40]	; 0x28
     9ba:	eb01 00c0 	add.w	r0, r1, r0, lsl #3
     9be:	e9c0 2300 	strd	r2, r3, [r0]
     9c2:	2001      	movs	r0, #1
     9c4:	f886 003d 	strb.w	r0, [r6, #61]	; 0x3d
     9c8:	f886 0035 	strb.w	r0, [r6, #53]	; 0x35
     9cc:	e02a      	b.n	a24 <iot_image::board::edge::common::run+0x458>
     9ce:	f896 003c 	ldrb.w	r0, [r6, #60]	; 0x3c
     9d2:	b1d8      	cbz	r0, a0c <iot_image::board::edge::common::run+0x440>
     9d4:	6830      	ldr	r0, [r6, #0]
     9d6:	2801      	cmp	r0, #1
     9d8:	d022      	beq.n	a20 <iot_image::board::edge::common::run+0x454>
     9da:	22ff      	movs	r2, #255	; 0xff
     9dc:	f64f 7000 	movw	r0, #65280	; 0xff00
     9e0:	b2d1      	uxtb	r1, r2
     9e2:	f2c0 00ff 	movt	r0, #255	; 0xff
     9e6:	4028      	ands	r0, r5
     9e8:	ea40 6005 	orr.w	r0, r0, r5, lsl #24
     9ec:	4308      	orrs	r0, r1
     9ee:	9030      	str	r0, [sp, #192]	; 0xc0
     9f0:	f8cd 90c8 	str.w	r9, [sp, #200]	; 0xc8
     9f4:	4651      	mov	r1, sl
     9f6:	9830      	ldr	r0, [sp, #192]	; 0xc0
     9f8:	9050      	str	r0, [sp, #320]	; 0x140
     9fa:	2004      	movs	r0, #4
     9fc:	9031      	str	r0, [sp, #196]	; 0xc4
     9fe:	a850      	add	r0, sp, #320	; 0x140
     a00:	9030      	str	r0, [sp, #192]	; 0xc0
     a02:	2004      	movs	r0, #4
     a04:	f8cd b144 	str.w	fp, [sp, #324]	; 0x144
     a08:	df00      	svc	0
     a0a:	e61e      	b.n	64a <iot_image::board::edge::common::run+0x7e>
     a0c:	f896 0034 	ldrb.w	r0, [r6, #52]	; 0x34
     a10:	22ff      	movs	r2, #255	; 0xff
     a12:	2802      	cmp	r0, #2
     a14:	d0e2      	beq.n	9dc <iot_image::board::edge::common::run+0x410>
     a16:	07c0      	lsls	r0, r0, #31
     a18:	bf04      	itt	eq
     a1a:	6830      	ldreq	r0, [r6, #0]
     a1c:	2801      	cmpeq	r0, #1
     a1e:	d1dd      	bne.n	9dc <iot_image::board::edge::common::run+0x410>
     a20:	2002      	movs	r0, #2
     a22:	6030      	str	r0, [r6, #0]
     a24:	6a70      	ldr	r0, [r6, #36]	; 0x24
     a26:	2801      	cmp	r0, #1
     a28:	f200 8100 	bhi.w	c2c <iot_image::board::edge::common::run+0x660>
     a2c:	eb06 00c0 	add.w	r0, r6, r0, lsl #3
     a30:	e9d0 2c05 	ldrd	r2, ip, [r0, #20]
     a34:	f8c0 9014 	str.w	r9, [r0, #20]
     a38:	4630      	mov	r0, r6
     a3a:	b362      	cbz	r2, a96 <iot_image::board::edge::common::run+0x4ca>
     a3c:	f810 3f34 	ldrb.w	r3, [r0, #52]!
     a40:	f850 4c10 	ldr.w	r4, [r0, #-16]
     a44:	2b02      	cmp	r3, #2
     a46:	f1c4 0401 	rsb	r4, r4, #1
     a4a:	f840 4c10 	str.w	r4, [r0, #-16]
     a4e:	d033      	beq.n	ab8 <iot_image::board::edge::common::run+0x4ec>
     a50:	f896 4030 	ldrb.w	r4, [r6, #48]	; 0x30
     a54:	2c01      	cmp	r4, #1
     a56:	f040 80ec 	bne.w	c32 <iot_image::board::edge::common::run+0x666>
     a5a:	6af4      	ldr	r4, [r6, #44]	; 0x2c
     a5c:	2c00      	cmp	r4, #0
     a5e:	f000 80e8 	beq.w	c32 <iot_image::board::edge::common::run+0x666>
     a62:	6ab1      	ldr	r1, [r6, #40]	; 0x28
     a64:	458c      	cmp	ip, r1
     a66:	bf02      	ittt	eq
     a68:	42a2      	cmpeq	r2, r4
     a6a:	2101      	moveq	r1, #1
     a6c:	f886 1036 	strbeq.w	r1, [r6, #54]	; 0x36
     a70:	07d9      	lsls	r1, r3, #31
     a72:	d016      	beq.n	aa2 <iot_image::board::edge::common::run+0x4d6>
     a74:	f896 0036 	ldrb.w	r0, [r6, #54]	; 0x36
     a78:	2801      	cmp	r0, #1
     a7a:	d122      	bne.n	ac2 <iot_image::board::edge::common::run+0x4f6>
     a7c:	6930      	ldr	r0, [r6, #16]
     a7e:	b300      	cbz	r0, ac2 <iot_image::board::edge::common::run+0x4f6>
     a80:	2102      	movs	r1, #2
     a82:	f886 9030 	strb.w	r9, [r6, #48]	; 0x30
     a86:	f886 1034 	strb.w	r1, [r6, #52]	; 0x34
     a8a:	2101      	movs	r1, #1
     a8c:	7800      	ldrb	r0, [r0, #0]
     a8e:	f886 1038 	strb.w	r1, [r6, #56]	; 0x38
     a92:	2139      	movs	r1, #57	; 0x39
     a94:	e00b      	b.n	aae <iot_image::board::edge::common::run+0x4e2>
     a96:	f810 1f34 	ldrb.w	r1, [r0, #52]!
     a9a:	2902      	cmp	r1, #2
     a9c:	d00c      	beq.n	ab8 <iot_image::board::edge::common::run+0x4ec>
     a9e:	07c9      	lsls	r1, r1, #31
     aa0:	d1e8      	bne.n	a74 <iot_image::board::edge::common::run+0x4a8>
     aa2:	6931      	ldr	r1, [r6, #16]
     aa4:	b169      	cbz	r1, ac2 <iot_image::board::edge::common::run+0x4f6>
     aa6:	2102      	movs	r1, #2
     aa8:	7001      	strb	r1, [r0, #0]
     aaa:	2000      	movs	r0, #0
     aac:	2130      	movs	r1, #48	; 0x30
     aae:	5470      	strb	r0, [r6, r1]
     ab0:	f896 0034 	ldrb.w	r0, [r6, #52]	; 0x34
     ab4:	2802      	cmp	r0, #2
     ab6:	d104      	bne.n	ac2 <iot_image::board::edge::common::run+0x4f6>
     ab8:	f896 0038 	ldrb.w	r0, [r6, #56]	; 0x38
     abc:	b908      	cbnz	r0, ac2 <iot_image::board::edge::common::run+0x4f6>
     abe:	f8a6 903a 	strh.w	r9, [r6, #58]	; 0x3a
     ac2:	f045 0280 	orr.w	r2, r5, #128	; 0x80
     ac6:	e789      	b.n	9dc <iot_image::board::edge::common::run+0x410>
     ac8:	68f0      	ldr	r0, [r6, #12]
     aca:	6130      	str	r0, [r6, #16]
     acc:	f896 0034 	ldrb.w	r0, [r6, #52]	; 0x34
     ad0:	2802      	cmp	r0, #2
     ad2:	d0a7      	beq.n	a24 <iot_image::board::edge::common::run+0x458>
     ad4:	07c0      	lsls	r0, r0, #31
     ad6:	f43f af2e 	beq.w	936 <iot_image::board::edge::common::run+0x36a>
     ada:	e7a3      	b.n	a24 <iot_image::board::edge::common::run+0x458>
     adc:	9801      	ldr	r0, [sp, #4]
     ade:	f64f 7100 	movw	r1, #65280	; 0xff00
     ae2:	9c0a      	ldr	r4, [sp, #40]	; 0x28
     ae4:	f2c0 01ff 	movt	r1, #255	; 0xff
     ae8:	4029      	ands	r1, r5
     aea:	4060      	eors	r0, r4
     aec:	07c0      	lsls	r0, r0, #31
     aee:	4620      	mov	r0, r4
     af0:	bf18      	it	ne
     af2:	f040 0002 	orrne.w	r0, r0, #2
     af6:	ea41 6000 	orr.w	r0, r1, r0, lsl #24
     afa:	4651      	mov	r1, sl
     afc:	f040 002e 	orr.w	r0, r0, #46	; 0x2e
     b00:	9030      	str	r0, [sp, #192]	; 0xc0
     b02:	f8cd 90c8 	str.w	r9, [sp, #200]	; 0xc8
     b06:	9830      	ldr	r0, [sp, #192]	; 0xc0
     b08:	9050      	str	r0, [sp, #320]	; 0x140
     b0a:	2004      	movs	r0, #4
     b0c:	9031      	str	r0, [sp, #196]	; 0xc4
     b0e:	a850      	add	r0, sp, #320	; 0x140
     b10:	9030      	str	r0, [sp, #192]	; 0xc0
     b12:	2004      	movs	r0, #4
     b14:	f8cd b144 	str.w	fp, [sp, #324]	; 0x144
     b18:	df00      	svc	0
     b1a:	9401      	str	r4, [sp, #4]
     b1c:	2002      	movs	r0, #2
     b1e:	9b09      	ldr	r3, [sp, #36]	; 0x24
     b20:	900a      	str	r0, [sp, #40]	; 0x28
     b22:	e591      	b.n	648 <iot_image::board::edge::common::run+0x7c>
     b24:	2101      	movs	r1, #1
     b26:	aa2e      	add	r2, sp, #184	; 0xb8
     b28:	f803 1016 	strb.w	r1, [r3, r6, lsl #1]
     b2c:	f1b8 0f4f 	cmp.w	r8, #79	; 0x4f
     b30:	9903      	ldr	r1, [sp, #12]
     b32:	f820 9c40 	strh.w	r9, [r0, #-64]
     b36:	f800 9c42 	strb.w	r9, [r0, #-66]
     b3a:	eb03 0046 	add.w	r0, r3, r6, lsl #1
     b3e:	f812 c001 	ldrb.w	ip, [r2, r1]
     b42:	f880 8001 	strb.w	r8, [r0, #1]
     b46:	9805      	ldr	r0, [sp, #20]
     b48:	f802 8001 	strb.w	r8, [r2, r1]
     b4c:	eba0 000c 	sub.w	r0, r0, ip
     b50:	4440      	add	r0, r8
     b52:	9005      	str	r0, [sp, #20]
     b54:	f8ad 00bc 	strh.w	r0, [sp, #188]	; 0xbc
     b58:	f04f 0000 	mov.w	r0, #0
     b5c:	bf88      	it	hi
     b5e:	2001      	movhi	r0, #1
     b60:	9009      	str	r0, [sp, #36]	; 0x24
     b62:	1c48      	adds	r0, r1, #1
     b64:	f1b8 0f4f 	cmp.w	r8, #79	; 0x4f
     b68:	f000 0003 	and.w	r0, r0, #3
     b6c:	9003      	str	r0, [sp, #12]
     b6e:	d92f      	bls.n	bd0 <iot_image::board::edge::common::run+0x604>
     b70:	f64f 7000 	movw	r0, #65280	; 0xff00
     b74:	e9cd 9931 	strd	r9, r9, [sp, #196]	; 0xc4
     b78:	f2c0 00ff 	movt	r0, #255	; 0xff
     b7c:	4005      	ands	r5, r0
     b7e:	f045 0009 	orr.w	r0, r5, #9
     b82:	9030      	str	r0, [sp, #192]	; 0xc0
     b84:	f8cd b144 	str.w	fp, [sp, #324]	; 0x144
     b88:	4651      	mov	r1, sl
     b8a:	2001      	movs	r0, #1
     b8c:	df00      	svc	0
     b8e:	900a      	str	r0, [sp, #40]	; 0x28
     b90:	ea45 6008 	orr.w	r0, r5, r8, lsl #24
     b94:	f04f 0804 	mov.w	r8, #4
     b98:	f040 0029 	orr.w	r0, r0, #41	; 0x29
     b9c:	9030      	str	r0, [sp, #192]	; 0xc0
     b9e:	f8cd 90c8 	str.w	r9, [sp, #200]	; 0xc8
     ba2:	ad50      	add	r5, sp, #320	; 0x140
     ba4:	9830      	ldr	r0, [sp, #192]	; 0xc0
     ba6:	4651      	mov	r1, sl
     ba8:	9050      	str	r0, [sp, #320]	; 0x140
     baa:	2004      	movs	r0, #4
     bac:	f8cd 80c4 	str.w	r8, [sp, #196]	; 0xc4
     bb0:	9530      	str	r5, [sp, #192]	; 0xc0
     bb2:	f8cd b144 	str.w	fp, [sp, #324]	; 0x144
     bb6:	df00      	svc	0
     bb8:	980a      	ldr	r0, [sp, #40]	; 0x28
     bba:	a930      	add	r1, sp, #192	; 0xc0
     bbc:	9030      	str	r0, [sp, #192]	; 0xc0
     bbe:	9830      	ldr	r0, [sp, #192]	; 0xc0
     bc0:	e881 0320 	stmia.w	r1, {r5, r8, r9}
     bc4:	4651      	mov	r1, sl
     bc6:	e9cd 0b50 	strd	r0, fp, [sp, #320]	; 0x140
     bca:	2004      	movs	r0, #4
     bcc:	df00      	svc	0
     bce:	e025      	b.n	c1c <iot_image::board::edge::common::run+0x650>
     bd0:	f64f 7000 	movw	r0, #65280	; 0xff00
     bd4:	4651      	mov	r1, sl
     bd6:	f2c0 00ff 	movt	r0, #255	; 0xff
     bda:	4005      	ands	r5, r0
     bdc:	ea45 6008 	orr.w	r0, r5, r8, lsl #24
     be0:	f50d 78a0 	add.w	r8, sp, #320	; 0x140
     be4:	f040 0029 	orr.w	r0, r0, #41	; 0x29
     be8:	9030      	str	r0, [sp, #192]	; 0xc0
     bea:	f8cd 90c8 	str.w	r9, [sp, #200]	; 0xc8
     bee:	9830      	ldr	r0, [sp, #192]	; 0xc0
     bf0:	9050      	str	r0, [sp, #320]	; 0x140
     bf2:	2004      	movs	r0, #4
     bf4:	9031      	str	r0, [sp, #196]	; 0xc4
     bf6:	f8cd 80c0 	str.w	r8, [sp, #192]	; 0xc0
     bfa:	f8cd b144 	str.w	fp, [sp, #324]	; 0x144
     bfe:	df00      	svc	0
     c00:	f045 002a 	orr.w	r0, r5, #42	; 0x2a
     c04:	9030      	str	r0, [sp, #192]	; 0xc0
     c06:	f8cd 90c8 	str.w	r9, [sp, #200]	; 0xc8
     c0a:	4651      	mov	r1, sl
     c0c:	9830      	ldr	r0, [sp, #192]	; 0xc0
     c0e:	9050      	str	r0, [sp, #320]	; 0x140
     c10:	2004      	movs	r0, #4
     c12:	e9cd 8030 	strd	r8, r0, [sp, #192]	; 0xc0
     c16:	f8cd b144 	str.w	fp, [sp, #324]	; 0x144
     c1a:	df00      	svc	0
     c1c:	9b09      	ldr	r3, [sp, #36]	; 0x24
     c1e:	a82d      	add	r0, sp, #180	; 0xb4
     c20:	930a      	str	r3, [sp, #40]	; 0x28
     c22:	a92e      	add	r1, sp, #184	; 0xb8
     c24:	9408      	str	r4, [sp, #32]
     c26:	f8dd 801c 	ldr.w	r8, [sp, #28]
     c2a:	e4ff      	b.n	62c <iot_image::board::edge::common::run+0x60>
     c2c:	2102      	movs	r1, #2
     c2e:	f000 f83e 	bl	cae <core::panicking::panic_bounds_check>
     c32:	f000 f848 	bl	cc6 <core::option::unwrap_failed>
     c36:	f640 70a0 	movw	r0, #4000	; 0xfa0
     c3a:	2109      	movs	r1, #9
     c3c:	f2c0 0000 	movt	r0, #0
     c40:	f000 f84a 	bl	cd8 <core::option::expect_failed>
     c44:	2000      	movs	r0, #0
     c46:	f1a7 018a 	sub.w	r1, r7, #138	; 0x8a
     c4a:	9030      	str	r0, [sp, #192]	; 0xc0
     c4c:	a82f      	add	r0, sp, #188	; 0xbc
     c4e:	aa30      	add	r2, sp, #192	; 0xc0
     c50:	f7ff fa89 	bl	166 <core::panicking::assert_failed>
     c54:	f241 0001 	movw	r0, #4097	; 0x1001
     c58:	211e      	movs	r1, #30
     c5a:	f2c0 0000 	movt	r0, #0
     c5e:	f000 f83b 	bl	cd8 <core::option::expect_failed>
     c62:	f640 70a9 	movw	r0, #4009	; 0xfa9
     c66:	211e      	movs	r1, #30
     c68:	f2c0 0000 	movt	r0, #0
     c6c:	f000 f834 	bl	cd8 <core::option::expect_failed>
