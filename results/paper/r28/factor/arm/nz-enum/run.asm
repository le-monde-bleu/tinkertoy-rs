     548:	b580      	push	{r7, lr}
     54a:	466f      	mov	r7, sp
     54c:	b0e2      	sub	sp, #392	; 0x188
     54e:	f10d 0832 	add.w	r8, sp, #50	; 0x32
     552:	f10d 09d0 	add.w	r9, sp, #208	; 0xd0
     556:	f108 0001 	add.w	r0, r8, #1
     55a:	f240 031c 	movw	r3, #28
     55e:	900b      	str	r0, [sp, #44]	; 0x2c
     560:	f109 0048 	add.w	r0, r9, #72	; 0x48
     564:	f50d 7ab8 	add.w	sl, sp, #368	; 0x170
     568:	f04f 0b00 	mov.w	fp, #0
     56c:	900a      	str	r0, [sp, #40]	; 0x28
     56e:	2000      	movs	r0, #0
     570:	f2c2 0300 	movt	r3, #8192	; 0x2000
     574:	464a      	mov	r2, r9
     576:	f8ad b032 	strh.w	fp, [sp, #50]	; 0x32
     57a:	9001      	str	r0, [sp, #4]
     57c:	681d      	ldr	r5, [r3, #0]
     57e:	1c6e      	adds	r6, r5, #1
     580:	f080 8383 	bcs.w	c8a <iot_image::board::edge::common::run+0x742>
     584:	e853 4f00 	ldrex	r4, [r3]
     588:	42ac      	cmp	r4, r5
     58a:	d108      	bne.n	59e <iot_image::board::edge::common::run+0x56>
     58c:	e843 6500 	strex	r5, r6, [r3]
     590:	2d00      	cmp	r5, #0
     592:	f04f 0500 	mov.w	r5, #0
     596:	bf08      	it	eq
     598:	f04f 35ff 	moveq.w	r5, #4294967295
     59c:	e002      	b.n	5a4 <iot_image::board::edge::common::run+0x5c>
     59e:	2500      	movs	r5, #0
     5a0:	f3bf 8f2f 	clrex
     5a4:	07ed      	lsls	r5, r5, #31
     5a6:	4625      	mov	r5, r4
     5a8:	d0e9      	beq.n	57e <iot_image::board::edge::common::run+0x36>
     5aa:	ad0d      	add	r5, sp, #52	; 0x34
     5ac:	4656      	mov	r6, sl
     5ae:	e895 5001 	ldmia.w	r5, {r0, ip, lr}
     5b2:	e886 5001 	stmia.w	r6, {r0, ip, lr}
     5b6:	a85f      	add	r0, sp, #380	; 0x17c
     5b8:	f50d 7eb2 	add.w	lr, sp, #356	; 0x164
     5bc:	c822      	ldmia	r0!, {r1, r5}
     5be:	f102 0c04 	add.w	ip, r2, #4
     5c2:	4676      	mov	r6, lr
     5c4:	c622      	stmia	r6!, {r1, r5}
     5c6:	4651      	mov	r1, sl
     5c8:	8800      	ldrh	r0, [r0, #0]
     5ca:	8030      	strh	r0, [r6, #0]
     5cc:	f8bd 00c8 	ldrh.w	r0, [sp, #200]	; 0xc8
     5d0:	f8ad 0160 	strh.w	r0, [sp, #352]	; 0x160
     5d4:	f89d 00ca 	ldrb.w	r0, [sp, #202]	; 0xca
     5d8:	f88d 0162 	strb.w	r0, [sp, #354]	; 0x162
     5dc:	f8c2 b000 	str.w	fp, [r2]
     5e0:	e891 0061 	ldmia.w	r1, {r0, r5, r6}
     5e4:	4671      	mov	r1, lr
     5e6:	e88c 0061 	stmia.w	ip, {r0, r5, r6}
     5ea:	f102 0028 	add.w	r0, r2, #40	; 0x28
     5ee:	f8c2 b024 	str.w	fp, [r2, #36]	; 0x24
     5f2:	f8c2 b01c 	str.w	fp, [r2, #28]
     5f6:	e9c2 8b04 	strd	r8, fp, [r2, #16]
     5fa:	c960      	ldmia	r1!, {r5, r6}
     5fc:	c060      	stmia	r0!, {r5, r6}
     5fe:	2602      	movs	r6, #2
     600:	8809      	ldrh	r1, [r1, #0]
     602:	8001      	strh	r1, [r0, #0]
     604:	f8bd 0160 	ldrh.w	r0, [sp, #352]	; 0x160
     608:	f8a2 003d 	strh.w	r0, [r2, #61]	; 0x3d
     60c:	f89d 0162 	ldrb.w	r0, [sp, #354]	; 0x162
     610:	f882 003f 	strb.w	r0, [r2, #63]	; 0x3f
     614:	9801      	ldr	r0, [sp, #4]
     616:	f882 b03c 	strb.w	fp, [r2, #60]	; 0x3c
     61a:	e9c2 4b0d 	strd	r4, fp, [r2, #52]	; 0x34
     61e:	f882 6032 	strb.w	r6, [r2, #50]	; 0x32
     622:	07c0      	lsls	r0, r0, #31
     624:	f8c2 b042 	str.w	fp, [r2, #66]	; 0x42
     628:	f04f 0001 	mov.w	r0, #1
     62c:	f882 b040 	strb.w	fp, [r2, #64]	; 0x40
     630:	e9dd 280a 	ldrd	r2, r8, [sp, #40]	; 0x28
     634:	9001      	str	r0, [sp, #4]
     636:	d0a1      	beq.n	57c <iot_image::board::edge::common::run+0x34>
     638:	ac0d      	add	r4, sp, #52	; 0x34
     63a:	4649      	mov	r1, r9
     63c:	2290      	movs	r2, #144	; 0x90
     63e:	4620      	mov	r0, r4
     640:	f000 fbb3 	bl	daa <__aeabi_memcpy4>
     644:	f104 0042 	add.w	r0, r4, #66	; 0x42
     648:	2100      	movs	r1, #0
     64a:	900a      	str	r0, [sp, #40]	; 0x28
     64c:	a832      	add	r0, sp, #200	; 0xc8
     64e:	9106      	str	r1, [sp, #24]
     650:	2102      	movs	r1, #2
     652:	f50d 7bb8 	add.w	fp, sp, #368	; 0x170
     656:	f50d 7abe 	add.w	sl, sp, #380	; 0x17c
     65a:	f04f 0800 	mov.w	r8, #0
     65e:	910b      	str	r1, [sp, #44]	; 0x2c
     660:	2100      	movs	r1, #0
     662:	f8ad 80c4 	strh.w	r8, [sp, #196]	; 0xc4
     666:	f8cd 80c8 	str.w	r8, [sp, #200]	; 0xc8
     66a:	f8cd 8164 	str.w	r8, [sp, #356]	; 0x164
     66e:	f8ad 8160 	strh.w	r8, [sp, #352]	; 0x160
     672:	9108      	str	r1, [sp, #32]
     674:	9104      	str	r1, [sp, #16]
     676:	9102      	str	r1, [sp, #8]
     678:	eb00 0044 	add.w	r0, r0, r4, lsl #1
     67c:	9007      	str	r0, [sp, #28]
     67e:	9806      	ldr	r0, [sp, #24]
     680:	a959      	add	r1, sp, #356	; 0x164
     682:	f020 0003 	bic.w	r0, r0, #3
     686:	0580      	lsls	r0, r0, #22
     688:	9003      	str	r0, [sp, #12]
     68a:	9804      	ldr	r0, [sp, #16]
     68c:	3801      	subs	r0, #1
     68e:	f000 0003 	and.w	r0, r0, #3
     692:	4408      	add	r0, r1
     694:	9005      	str	r0, [sp, #20]
     696:	9209      	str	r2, [sp, #36]	; 0x24
     698:	f8cd 80d8 	str.w	r8, [sp, #216]	; 0xd8
     69c:	4659      	mov	r1, fp
     69e:	e9cd 8834 	strd	r8, r8, [sp, #208]	; 0xd0
     6a2:	2003      	movs	r0, #3
     6a4:	f8cd 9170 	str.w	r9, [sp, #368]	; 0x170
     6a8:	df00      	svc	0
     6aa:	2800      	cmp	r0, #0
     6ac:	d0f4      	beq.n	698 <iot_image::board::edge::common::run+0x150>
     6ae:	4605      	mov	r5, r0
     6b0:	f44f 407f 	mov.w	r0, #65280	; 0xff00
     6b4:	ea00 2015 	and.w	r0, r0, r5, lsr #8
     6b8:	b2a9      	uxth	r1, r5
     6ba:	ea40 2611 	orr.w	r6, r0, r1, lsr #8
     6be:	b2ea      	uxtb	r2, r5
     6c0:	ea4f 6c15 	mov.w	ip, r5, lsr #24
     6c4:	2a07      	cmp	r2, #7
     6c6:	f000 80a7 	beq.w	818 <iot_image::board::edge::common::run+0x2d0>
     6ca:	2a08      	cmp	r2, #8
     6cc:	f000 8074 	beq.w	7b8 <iot_image::board::edge::common::run+0x270>
     6d0:	2a09      	cmp	r2, #9
     6d2:	bf08      	it	eq
     6d4:	ebb8 6f15 	cmpeq.w	r8, r5, lsr #24
     6d8:	f040 80d8 	bne.w	88c <iot_image::board::edge::common::run+0x344>
     6dc:	980b      	ldr	r0, [sp, #44]	; 0x2c
     6de:	b2c0      	uxtb	r0, r0
     6e0:	2802      	cmp	r0, #2
     6e2:	bf1c      	itt	ne
     6e4:	9809      	ldrne	r0, [sp, #36]	; 0x24
     6e6:	f010 0001 	andsne.w	r0, r0, #1
     6ea:	f000 80cf 	beq.w	88c <iot_image::board::edge::common::run+0x344>
     6ee:	9808      	ldr	r0, [sp, #32]
     6f0:	4286      	cmp	r6, r0
     6f2:	f040 80cb 	bne.w	88c <iot_image::board::edge::common::run+0x344>
     6f6:	ab59      	add	r3, sp, #356	; 0x164
     6f8:	2000      	movs	r0, #0
     6fa:	2100      	movs	r1, #0
     6fc:	5c5a      	ldrb	r2, [r3, r1]
     6fe:	3101      	adds	r1, #1
     700:	2904      	cmp	r1, #4
     702:	4410      	add	r0, r2
     704:	d1fa      	bne.n	6fc <iot_image::board::edge::common::run+0x1b4>
     706:	9906      	ldr	r1, [sp, #24]
     708:	f827 0cba 	strh.w	r0, [r7, #-186]
     70c:	b280      	uxth	r0, r0
     70e:	b289      	uxth	r1, r1
     710:	4281      	cmp	r1, r0
     712:	f040 82a4 	bne.w	c5e <iot_image::board::edge::common::run+0x716>
     716:	f8cd 80d8 	str.w	r8, [sp, #216]	; 0xd8
     71a:	4659      	mov	r1, fp
     71c:	e9cd 8834 	strd	r8, r8, [sp, #208]	; 0xd0
     720:	200a      	movs	r0, #10
     722:	f8cd 9170 	str.w	r9, [sp, #368]	; 0x170
     726:	df00      	svc	0
     728:	2800      	cmp	r0, #0
     72a:	f000 82a0 	beq.w	c6e <iot_image::board::edge::common::run+0x726>
     72e:	4604      	mov	r4, r0
     730:	f64f 7000 	movw	r0, #65280	; 0xff00
     734:	f2c0 00ff 	movt	r0, #255	; 0xff
     738:	4005      	ands	r5, r0
     73a:	f045 002d 	orr.w	r0, r5, #45	; 0x2d
     73e:	9034      	str	r0, [sp, #208]	; 0xd0
     740:	2600      	movs	r6, #0
     742:	f8cd 9170 	str.w	r9, [sp, #368]	; 0x170
     746:	9834      	ldr	r0, [sp, #208]	; 0xd0
     748:	4659      	mov	r1, fp
     74a:	905f      	str	r0, [sp, #380]	; 0x17c
     74c:	2004      	movs	r0, #4
     74e:	9636      	str	r6, [sp, #216]	; 0xd8
     750:	e9cd a034 	strd	sl, r0, [sp, #208]	; 0xd0
     754:	df00      	svc	0
     756:	9434      	str	r4, [sp, #208]	; 0xd0
     758:	2404      	movs	r4, #4
     75a:	9636      	str	r6, [sp, #216]	; 0xd8
     75c:	4659      	mov	r1, fp
     75e:	9834      	ldr	r0, [sp, #208]	; 0xd0
     760:	905f      	str	r0, [sp, #380]	; 0x17c
     762:	2004      	movs	r0, #4
     764:	e9cd a434 	strd	sl, r4, [sp, #208]	; 0xd0
     768:	f8cd 9170 	str.w	r9, [sp, #368]	; 0x170
     76c:	df00      	svc	0
     76e:	9636      	str	r6, [sp, #216]	; 0xd8
     770:	e9cd 6634 	strd	r6, r6, [sp, #208]	; 0xd0
     774:	4659      	mov	r1, fp
     776:	f8cd 9170 	str.w	r9, [sp, #368]	; 0x170
     77a:	2007      	movs	r0, #7
     77c:	df00      	svc	0
     77e:	9034      	str	r0, [sp, #208]	; 0xd0
     780:	9636      	str	r6, [sp, #216]	; 0xd8
     782:	4659      	mov	r1, fp
     784:	9834      	ldr	r0, [sp, #208]	; 0xd0
     786:	905f      	str	r0, [sp, #380]	; 0x17c
     788:	2004      	movs	r0, #4
     78a:	e9cd a434 	strd	sl, r4, [sp, #208]	; 0xd0
     78e:	f8cd 9170 	str.w	r9, [sp, #368]	; 0x170
     792:	df00      	svc	0
     794:	9803      	ldr	r0, [sp, #12]
     796:	4659      	mov	r1, fp
     798:	4328      	orrs	r0, r5
     79a:	f040 002c 	orr.w	r0, r0, #44	; 0x2c
     79e:	9034      	str	r0, [sp, #208]	; 0xd0
     7a0:	9636      	str	r6, [sp, #216]	; 0xd8
     7a2:	9834      	ldr	r0, [sp, #208]	; 0xd0
     7a4:	905f      	str	r0, [sp, #380]	; 0x17c
     7a6:	2000      	movs	r0, #0
     7a8:	9009      	str	r0, [sp, #36]	; 0x24
     7aa:	2004      	movs	r0, #4
     7ac:	e9cd a434 	strd	sl, r4, [sp, #208]	; 0xd0
     7b0:	f8cd 9170 	str.w	r9, [sp, #368]	; 0x170
     7b4:	df00      	svc	0
     7b6:	e76f      	b.n	698 <iot_image::board::edge::common::run+0x150>
     7b8:	980b      	ldr	r0, [sp, #44]	; 0x2c
     7ba:	b2c1      	uxtb	r1, r0
     7bc:	2902      	cmp	r1, #2
     7be:	d065      	beq.n	88c <iot_image::board::edge::common::run+0x344>
     7c0:	9809      	ldr	r0, [sp, #36]	; 0x24
     7c2:	07c0      	lsls	r0, r0, #31
     7c4:	d162      	bne.n	88c <iot_image::board::edge::common::run+0x344>
     7c6:	9808      	ldr	r0, [sp, #32]
     7c8:	4286      	cmp	r6, r0
     7ca:	bf08      	it	eq
     7cc:	4561      	cmpeq	r1, ip
     7ce:	d15d      	bne.n	88c <iot_image::board::edge::common::run+0x344>
     7d0:	9a07      	ldr	r2, [sp, #28]
     7d2:	7811      	ldrb	r1, [r2, #0]
     7d4:	7850      	ldrb	r0, [r2, #1]
     7d6:	2901      	cmp	r1, #1
     7d8:	f882 8000 	strb.w	r8, [r2]
     7dc:	d104      	bne.n	7e8 <iot_image::board::edge::common::run+0x2a0>
     7de:	9905      	ldr	r1, [sp, #20]
     7e0:	7809      	ldrb	r1, [r1, #0]
     7e2:	4288      	cmp	r0, r1
     7e4:	f000 818b 	beq.w	afe <iot_image::board::edge::common::run+0x5b6>
     7e8:	f64f 7000 	movw	r0, #65280	; 0xff00
     7ec:	21ff      	movs	r1, #255	; 0xff
     7ee:	f2c0 00ff 	movt	r0, #255	; 0xff
     7f2:	f2c0 7100 	movt	r1, #1792	; 0x700
     7f6:	4028      	ands	r0, r5
     7f8:	4408      	add	r0, r1
     7fa:	4659      	mov	r1, fp
     7fc:	f100 7080 	add.w	r0, r0, #16777216	; 0x1000000
     800:	9034      	str	r0, [sp, #208]	; 0xd0
     802:	f8cd 80d8 	str.w	r8, [sp, #216]	; 0xd8
     806:	9834      	ldr	r0, [sp, #208]	; 0xd0
     808:	905f      	str	r0, [sp, #380]	; 0x17c
     80a:	2004      	movs	r0, #4
     80c:	e9cd a034 	strd	sl, r0, [sp, #208]	; 0xd0
     810:	f8cd 9170 	str.w	r9, [sp, #368]	; 0x170
     814:	df00      	svc	0
     816:	e73f      	b.n	698 <iot_image::board::edge::common::run+0x150>
     818:	980b      	ldr	r0, [sp, #44]	; 0x2c
     81a:	b2c0      	uxtb	r0, r0
     81c:	2802      	cmp	r0, #2
     81e:	d135      	bne.n	88c <iot_image::board::edge::common::run+0x344>
     820:	980a      	ldr	r0, [sp, #40]	; 0x28
     822:	ab32      	add	r3, sp, #200	; 0xc8
     824:	2190      	movs	r1, #144	; 0x90
     826:	b1c1      	cbz	r1, 85a <iot_image::board::edge::common::run+0x312>
     828:	f830 2b48 	ldrh.w	r2, [r0], #72
     82c:	3948      	subs	r1, #72	; 0x48
     82e:	42b2      	cmp	r2, r6
     830:	d1f9      	bne.n	826 <iot_image::board::edge::common::run+0x2de>
     832:	f810 1c4a 	ldrb.w	r1, [r0, #-74]
     836:	2901      	cmp	r1, #1
     838:	d10f      	bne.n	85a <iot_image::board::edge::common::run+0x312>
     83a:	f810 ac49 	ldrb.w	sl, [r0, #-73]
     83e:	f1ba 0f7d 	cmp.w	sl, #125	; 0x7d
     842:	d80a      	bhi.n	85a <iot_image::board::edge::common::run+0x312>
     844:	2400      	movs	r4, #0
     846:	2104      	movs	r1, #4
     848:	f813 2014 	ldrb.w	r2, [r3, r4, lsl #1]
     84c:	2a01      	cmp	r2, #1
     84e:	f040 8178 	bne.w	b42 <iot_image::board::edge::common::run+0x5fa>
     852:	3902      	subs	r1, #2
     854:	f104 0401 	add.w	r4, r4, #1
     858:	d1f6      	bne.n	848 <iot_image::board::edge::common::run+0x300>
     85a:	f64f 7000 	movw	r0, #65280	; 0xff00
     85e:	21ff      	movs	r1, #255	; 0xff
     860:	f2c0 00ff 	movt	r0, #255	; 0xff
     864:	f2c0 7100 	movt	r1, #1792	; 0x700
     868:	4028      	ands	r0, r5
     86a:	f50d 7abe 	add.w	sl, sp, #380	; 0x17c
     86e:	4308      	orrs	r0, r1
     870:	9034      	str	r0, [sp, #208]	; 0xd0
     872:	f8cd 80d8 	str.w	r8, [sp, #216]	; 0xd8
     876:	4659      	mov	r1, fp
     878:	9834      	ldr	r0, [sp, #208]	; 0xd0
     87a:	905f      	str	r0, [sp, #380]	; 0x17c
     87c:	2004      	movs	r0, #4
     87e:	9035      	str	r0, [sp, #212]	; 0xd4
     880:	f8cd a0d0 	str.w	sl, [sp, #208]	; 0xd0
     884:	f8cd 9170 	str.w	r9, [sp, #368]	; 0x170
     888:	df00      	svc	0
     88a:	e705      	b.n	698 <iot_image::board::edge::common::run+0x150>
     88c:	2e00      	cmp	r6, #0
     88e:	f000 80bc 	beq.w	a0a <iot_image::board::edge::common::run+0x4c2>
     892:	2a01      	cmp	r2, #1
     894:	d142      	bne.n	91c <iot_image::board::edge::common::run+0x3d4>
     896:	f8bd 10c4 	ldrh.w	r1, [sp, #196]	; 0xc4
     89a:	f64f 70ff 	movw	r0, #65535	; 0xffff
     89e:	22ff      	movs	r2, #255	; 0xff
     8a0:	4281      	cmp	r1, r0
     8a2:	f000 80b3 	beq.w	a0c <iot_image::board::edge::common::run+0x4c4>
     8a6:	3101      	adds	r1, #1
     8a8:	42b1      	cmp	r1, r6
     8aa:	bf08      	it	eq
     8ac:	ebb8 6f55 	cmpeq.w	r8, r5, lsr #25
     8b0:	f040 80ac 	bne.w	a0c <iot_image::board::edge::common::run+0x4c4>
     8b4:	eb0c 00cc 	add.w	r0, ip, ip, lsl #3
     8b8:	a90d      	add	r1, sp, #52	; 0x34
     8ba:	eb01 00c0 	add.w	r0, r1, r0, lsl #3
     8be:	f8b0 1042 	ldrh.w	r1, [r0, #66]	; 0x42
     8c2:	2900      	cmp	r1, #0
     8c4:	f040 80a2 	bne.w	a0c <iot_image::board::edge::common::run+0x4c4>
     8c8:	f890 1032 	ldrb.w	r1, [r0, #50]	; 0x32
     8cc:	2902      	cmp	r1, #2
     8ce:	bf04      	itt	eq
     8d0:	f890 103c 	ldrbeq.w	r1, [r0, #60]	; 0x3c
     8d4:	2900      	cmpeq	r1, #0
     8d6:	f040 8099 	bne.w	a0c <iot_image::board::edge::common::run+0x4c4>
     8da:	6b81      	ldr	r1, [r0, #56]	; 0x38
     8dc:	3101      	adds	r1, #1
     8de:	f000 8095 	beq.w	a0c <iot_image::board::edge::common::run+0x4c4>
     8e2:	6902      	ldr	r2, [r0, #16]
     8e4:	2401      	movs	r4, #1
     8e6:	6b43      	ldr	r3, [r0, #52]	; 0x34
     8e8:	2a00      	cmp	r2, #0
     8ea:	f880 403c 	strb.w	r4, [r0, #60]	; 0x3c
     8ee:	6381      	str	r1, [r0, #56]	; 0x38
     8f0:	f8c0 8010 	str.w	r8, [r0, #16]
     8f4:	f000 81c2 	beq.w	c7c <iot_image::board::edge::common::run+0x734>
     8f8:	f882 8000 	strb.w	r8, [r2]
     8fc:	e9c0 4100 	strd	r4, r1, [r0]
     900:	f880 8032 	strb.w	r8, [r0, #50]	; 0x32
     904:	8604      	strh	r4, [r0, #48]	; 0x30
     906:	e9c0 130a 	strd	r1, r3, [r0, #40]	; 0x28
     90a:	f8a0 8044 	strh.w	r8, [r0, #68]	; 0x44
     90e:	f8a0 6042 	strh.w	r6, [r0, #66]	; 0x42
     912:	e9c0 3202 	strd	r3, r2, [r0, #8]
     916:	f8ad 60c4 	strh.w	r6, [sp, #196]	; 0xc4
     91a:	e0ed      	b.n	af8 <iot_image::board::edge::common::run+0x5b0>
     91c:	990a      	ldr	r1, [sp, #40]	; 0x28
     91e:	2390      	movs	r3, #144	; 0x90
     920:	2b00      	cmp	r3, #0
     922:	d072      	beq.n	a0a <iot_image::board::edge::common::run+0x4c2>
     924:	460c      	mov	r4, r1
     926:	f101 0048 	add.w	r0, r1, #72	; 0x48
     92a:	f834 1942 	ldrh.w	r1, [r4], #-66
     92e:	3b48      	subs	r3, #72	; 0x48
     930:	42b1      	cmp	r1, r6
     932:	4601      	mov	r1, r0
     934:	d1f4      	bne.n	920 <iot_image::board::edge::common::run+0x3d8>
     936:	1e91      	subs	r1, r2, #2
     938:	2904      	cmp	r1, #4
     93a:	d866      	bhi.n	a0a <iot_image::board::edge::common::run+0x4c2>
     93c:	e8df f001 	tbb	[pc, r1]
     940:	3a235f03 	.word	0x3a235f03
     944:	0015      	.short	0x0015
     946:	0e68      	lsrs	r0, r5, #25
     948:	22ff      	movs	r2, #255	; 0xff
     94a:	283e      	cmp	r0, #62	; 0x3e
     94c:	d85e      	bhi.n	a0c <iot_image::board::edge::common::run+0x4c4>
     94e:	f894 0044 	ldrb.w	r0, [r4, #68]	; 0x44
     952:	07c0      	lsls	r0, r0, #31
     954:	bf04      	itt	eq
     956:	6820      	ldreq	r0, [r4, #0]
     958:	2801      	cmpeq	r0, #1
     95a:	d157      	bne.n	a0c <iot_image::board::edge::common::run+0x4c4>
     95c:	68e0      	ldr	r0, [r4, #12]
     95e:	f880 c000 	strb.w	ip, [r0]
     962:	2001      	movs	r0, #1
     964:	f884 0044 	strb.w	r0, [r4, #68]	; 0x44
     968:	e07f      	b.n	a6a <iot_image::board::edge::common::run+0x522>
     96a:	f894 0032 	ldrb.w	r0, [r4, #50]	; 0x32
     96e:	2802      	cmp	r0, #2
     970:	d04b      	beq.n	a0a <iot_image::board::edge::common::run+0x4c2>
     972:	f894 0030 	ldrb.w	r0, [r4, #48]	; 0x30
     976:	f884 8030 	strb.w	r8, [r4, #48]	; 0x30
     97a:	2801      	cmp	r0, #1
     97c:	d145      	bne.n	a0a <iot_image::board::edge::common::run+0x4c2>
     97e:	6920      	ldr	r0, [r4, #16]
     980:	2800      	cmp	r0, #0
     982:	d16d      	bne.n	a60 <iot_image::board::edge::common::run+0x518>
     984:	e071      	b.n	a6a <iot_image::board::edge::common::run+0x522>
     986:	6820      	ldr	r0, [r4, #0]
     988:	2802      	cmp	r0, #2
     98a:	d13e      	bne.n	a0a <iot_image::board::edge::common::run+0x4c2>
     98c:	f894 1032 	ldrb.w	r1, [r4, #50]	; 0x32
     990:	6860      	ldr	r0, [r4, #4]
     992:	2902      	cmp	r1, #2
     994:	f8c4 8000 	str.w	r8, [r4]
     998:	d009      	beq.n	9ae <iot_image::board::edge::common::run+0x466>
     99a:	6aa1      	ldr	r1, [r4, #40]	; 0x28
     99c:	4281      	cmp	r1, r0
     99e:	d106      	bne.n	9ae <iot_image::board::edge::common::run+0x466>
     9a0:	68a1      	ldr	r1, [r4, #8]
     9a2:	6ae2      	ldr	r2, [r4, #44]	; 0x2c
     9a4:	428a      	cmp	r2, r1
     9a6:	bf04      	itt	eq
     9a8:	6921      	ldreq	r1, [r4, #16]
     9aa:	2900      	cmpeq	r1, #0
     9ac:	d053      	beq.n	a56 <iot_image::board::edge::common::run+0x50e>
     9ae:	2800      	cmp	r0, #0
     9b0:	d05b      	beq.n	a6a <iot_image::board::edge::common::run+0x522>
     9b2:	e14d      	b.n	c50 <iot_image::board::edge::common::run+0x708>
     9b4:	f894 0044 	ldrb.w	r0, [r4, #68]	; 0x44
     9b8:	b338      	cbz	r0, a0a <iot_image::board::edge::common::run+0x4c2>
     9ba:	f894 0045 	ldrb.w	r0, [r4, #69]	; 0x45
     9be:	bb20      	cbnz	r0, a0a <iot_image::board::edge::common::run+0x4c2>
     9c0:	f894 0032 	ldrb.w	r0, [r4, #50]	; 0x32
     9c4:	2802      	cmp	r0, #2
     9c6:	d020      	beq.n	a0a <iot_image::board::edge::common::run+0x4c2>
     9c8:	6a60      	ldr	r0, [r4, #36]	; 0x24
     9ca:	2801      	cmp	r0, #1
     9cc:	f200 813d 	bhi.w	c4a <iot_image::board::edge::common::run+0x702>
     9d0:	f104 0114 	add.w	r1, r4, #20
     9d4:	f851 2030 	ldr.w	r2, [r1, r0, lsl #3]
     9d8:	2a00      	cmp	r2, #0
     9da:	bf18      	it	ne
     9dc:	f1c0 0001 	rsbne	r0, r0, #1
     9e0:	f851 2030 	ldr.w	r2, [r1, r0, lsl #3]
     9e4:	b98a      	cbnz	r2, a0a <iot_image::board::edge::common::run+0x4c2>
     9e6:	eb01 00c0 	add.w	r0, r1, r0, lsl #3
     9ea:	e9d4 230a 	ldrd	r2, r3, [r4, #40]	; 0x28
     9ee:	e9c0 2300 	strd	r2, r3, [r0]
     9f2:	2001      	movs	r0, #1
     9f4:	f884 0031 	strb.w	r0, [r4, #49]	; 0x31
     9f8:	f884 0045 	strb.w	r0, [r4, #69]	; 0x45
     9fc:	e035      	b.n	a6a <iot_image::board::edge::common::run+0x522>
     9fe:	f894 0044 	ldrb.w	r0, [r4, #68]	; 0x44
     a02:	b1c8      	cbz	r0, a38 <iot_image::board::edge::common::run+0x4f0>
     a04:	6820      	ldr	r0, [r4, #0]
     a06:	2801      	cmp	r0, #1
     a08:	d022      	beq.n	a50 <iot_image::board::edge::common::run+0x508>
     a0a:	22ff      	movs	r2, #255	; 0xff
     a0c:	f64f 7000 	movw	r0, #65280	; 0xff00
     a10:	b2d1      	uxtb	r1, r2
     a12:	f2c0 00ff 	movt	r0, #255	; 0xff
     a16:	4028      	ands	r0, r5
     a18:	ea40 6005 	orr.w	r0, r0, r5, lsl #24
     a1c:	4308      	orrs	r0, r1
     a1e:	9034      	str	r0, [sp, #208]	; 0xd0
     a20:	f8cd 80d8 	str.w	r8, [sp, #216]	; 0xd8
     a24:	4659      	mov	r1, fp
     a26:	9834      	ldr	r0, [sp, #208]	; 0xd0
     a28:	905f      	str	r0, [sp, #380]	; 0x17c
     a2a:	2004      	movs	r0, #4
     a2c:	e9cd a034 	strd	sl, r0, [sp, #208]	; 0xd0
     a30:	f8cd 9170 	str.w	r9, [sp, #368]	; 0x170
     a34:	df00      	svc	0
     a36:	e62f      	b.n	698 <iot_image::board::edge::common::run+0x150>
     a38:	f894 0032 	ldrb.w	r0, [r4, #50]	; 0x32
     a3c:	22ff      	movs	r2, #255	; 0xff
     a3e:	2802      	cmp	r0, #2
     a40:	d0e4      	beq.n	a0c <iot_image::board::edge::common::run+0x4c4>
     a42:	f894 0030 	ldrb.w	r0, [r4, #48]	; 0x30
     a46:	07c0      	lsls	r0, r0, #31
     a48:	bf04      	itt	eq
     a4a:	6820      	ldreq	r0, [r4, #0]
     a4c:	2801      	cmpeq	r0, #1
     a4e:	d1dd      	bne.n	a0c <iot_image::board::edge::common::run+0x4c4>
     a50:	2002      	movs	r0, #2
     a52:	6020      	str	r0, [r4, #0]
     a54:	e009      	b.n	a6a <iot_image::board::edge::common::run+0x522>
     a56:	68e0      	ldr	r0, [r4, #12]
     a58:	6120      	str	r0, [r4, #16]
     a5a:	f894 0030 	ldrb.w	r0, [r4, #48]	; 0x30
     a5e:	b920      	cbnz	r0, a6a <iot_image::board::edge::common::run+0x522>
     a60:	2002      	movs	r0, #2
     a62:	f884 803c 	strb.w	r8, [r4, #60]	; 0x3c
     a66:	f884 0032 	strb.w	r0, [r4, #50]	; 0x32
     a6a:	6a60      	ldr	r0, [r4, #36]	; 0x24
     a6c:	2801      	cmp	r0, #1
     a6e:	f200 80ec 	bhi.w	c4a <iot_image::board::edge::common::run+0x702>
     a72:	eb04 00c0 	add.w	r0, r4, r0, lsl #3
     a76:	e9d0 2305 	ldrd	r2, r3, [r0, #20]
     a7a:	f8c0 8014 	str.w	r8, [r0, #20]
     a7e:	b1a2      	cbz	r2, aaa <iot_image::board::edge::common::run+0x562>
     a80:	6a60      	ldr	r0, [r4, #36]	; 0x24
     a82:	f1c0 0001 	rsb	r0, r0, #1
     a86:	6260      	str	r0, [r4, #36]	; 0x24
     a88:	f894 0032 	ldrb.w	r0, [r4, #50]	; 0x32
     a8c:	2802      	cmp	r0, #2
     a8e:	d02e      	beq.n	aee <iot_image::board::edge::common::run+0x5a6>
     a90:	6ae1      	ldr	r1, [r4, #44]	; 0x2c
     a92:	428b      	cmp	r3, r1
     a94:	bf04      	itt	eq
     a96:	6aa1      	ldreq	r1, [r4, #40]	; 0x28
     a98:	428a      	cmpeq	r2, r1
     a9a:	d10a      	bne.n	ab2 <iot_image::board::edge::common::run+0x56a>
     a9c:	2001      	movs	r0, #1
     a9e:	f884 0032 	strb.w	r0, [r4, #50]	; 0x32
     aa2:	f894 0030 	ldrb.w	r0, [r4, #48]	; 0x30
     aa6:	b948      	cbnz	r0, abc <iot_image::board::edge::common::run+0x574>
     aa8:	e015      	b.n	ad6 <iot_image::board::edge::common::run+0x58e>
     aaa:	f894 0032 	ldrb.w	r0, [r4, #50]	; 0x32
     aae:	2802      	cmp	r0, #2
     ab0:	d01d      	beq.n	aee <iot_image::board::edge::common::run+0x5a6>
     ab2:	f894 1030 	ldrb.w	r1, [r4, #48]	; 0x30
     ab6:	b171      	cbz	r1, ad6 <iot_image::board::edge::common::run+0x58e>
     ab8:	07c0      	lsls	r0, r0, #31
     aba:	d01d      	beq.n	af8 <iot_image::board::edge::common::run+0x5b0>
     abc:	6920      	ldr	r0, [r4, #16]
     abe:	b1d8      	cbz	r0, af8 <iot_image::board::edge::common::run+0x5b0>
     ac0:	2102      	movs	r1, #2
     ac2:	f884 803c 	strb.w	r8, [r4, #60]	; 0x3c
     ac6:	f884 1032 	strb.w	r1, [r4, #50]	; 0x32
     aca:	2101      	movs	r1, #1
     acc:	7800      	ldrb	r0, [r0, #0]
     ace:	f884 1040 	strb.w	r1, [r4, #64]	; 0x40
     ad2:	2141      	movs	r1, #65	; 0x41
     ad4:	e006      	b.n	ae4 <iot_image::board::edge::common::run+0x59c>
     ad6:	6920      	ldr	r0, [r4, #16]
     ad8:	b170      	cbz	r0, af8 <iot_image::board::edge::common::run+0x5b0>
     ada:	2002      	movs	r0, #2
     adc:	213c      	movs	r1, #60	; 0x3c
     ade:	f884 0032 	strb.w	r0, [r4, #50]	; 0x32
     ae2:	2000      	movs	r0, #0
     ae4:	5460      	strb	r0, [r4, r1]
     ae6:	f894 0032 	ldrb.w	r0, [r4, #50]	; 0x32
     aea:	2802      	cmp	r0, #2
     aec:	d104      	bne.n	af8 <iot_image::board::edge::common::run+0x5b0>
     aee:	f894 0040 	ldrb.w	r0, [r4, #64]	; 0x40
     af2:	b908      	cbnz	r0, af8 <iot_image::board::edge::common::run+0x5b0>
     af4:	f8a4 8042 	strh.w	r8, [r4, #66]	; 0x42
     af8:	f045 0280 	orr.w	r2, r5, #128	; 0x80
     afc:	e786      	b.n	a0c <iot_image::board::edge::common::run+0x4c4>
     afe:	9802      	ldr	r0, [sp, #8]
     b00:	f64f 7100 	movw	r1, #65280	; 0xff00
     b04:	9c0b      	ldr	r4, [sp, #44]	; 0x2c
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
     b22:	9034      	str	r0, [sp, #208]	; 0xd0
     b24:	f8cd 80d8 	str.w	r8, [sp, #216]	; 0xd8
     b28:	9834      	ldr	r0, [sp, #208]	; 0xd0
     b2a:	905f      	str	r0, [sp, #380]	; 0x17c
     b2c:	2004      	movs	r0, #4
     b2e:	e9cd a034 	strd	sl, r0, [sp, #208]	; 0xd0
     b32:	f8cd 9170 	str.w	r9, [sp, #368]	; 0x170
     b36:	df00      	svc	0
     b38:	9402      	str	r4, [sp, #8]
     b3a:	2002      	movs	r0, #2
     b3c:	9a09      	ldr	r2, [sp, #36]	; 0x24
     b3e:	900b      	str	r0, [sp, #44]	; 0x2c
     b40:	e5a9      	b.n	696 <iot_image::board::edge::common::run+0x14e>
     b42:	9a04      	ldr	r2, [sp, #16]
     b44:	f50d 7cb2 	add.w	ip, sp, #356	; 0x164
     b48:	2101      	movs	r1, #1
     b4a:	f820 8c48 	strh.w	r8, [r0, #-72]
     b4e:	f800 8c4a 	strb.w	r8, [r0, #-74]
     b52:	eb03 0044 	add.w	r0, r3, r4, lsl #1
     b56:	f803 1014 	strb.w	r1, [r3, r4, lsl #1]
     b5a:	f1ba 0f4f 	cmp.w	sl, #79	; 0x4f
     b5e:	f81c 1002 	ldrb.w	r1, [ip, r2]
     b62:	f880 a001 	strb.w	sl, [r0, #1]
     b66:	9806      	ldr	r0, [sp, #24]
     b68:	f80c a002 	strb.w	sl, [ip, r2]
     b6c:	eba0 0001 	sub.w	r0, r0, r1
     b70:	4450      	add	r0, sl
     b72:	9006      	str	r0, [sp, #24]
     b74:	f8ad 0160 	strh.w	r0, [sp, #352]	; 0x160
     b78:	f04f 0000 	mov.w	r0, #0
     b7c:	bf88      	it	hi
     b7e:	2001      	movhi	r0, #1
     b80:	9009      	str	r0, [sp, #36]	; 0x24
     b82:	1c50      	adds	r0, r2, #1
     b84:	f1ba 0f4f 	cmp.w	sl, #79	; 0x4f
     b88:	f000 0003 	and.w	r0, r0, #3
     b8c:	9004      	str	r0, [sp, #16]
     b8e:	d931      	bls.n	bf4 <iot_image::board::edge::common::run+0x6ac>
     b90:	f64f 7000 	movw	r0, #65280	; 0xff00
     b94:	e9cd 8835 	strd	r8, r8, [sp, #212]	; 0xd4
     b98:	f2c0 00ff 	movt	r0, #255	; 0xff
     b9c:	4005      	ands	r5, r0
     b9e:	f045 0009 	orr.w	r0, r5, #9
     ba2:	9034      	str	r0, [sp, #208]	; 0xd0
     ba4:	f8cd 9170 	str.w	r9, [sp, #368]	; 0x170
     ba8:	4659      	mov	r1, fp
     baa:	2001      	movs	r0, #1
     bac:	df00      	svc	0
     bae:	900b      	str	r0, [sp, #44]	; 0x2c
     bb0:	ea45 600a 	orr.w	r0, r5, sl, lsl #24
     bb4:	2504      	movs	r5, #4
     bb6:	f040 0029 	orr.w	r0, r0, #41	; 0x29
     bba:	9034      	str	r0, [sp, #208]	; 0xd0
     bbc:	f8cd 80d8 	str.w	r8, [sp, #216]	; 0xd8
     bc0:	f50d 7abe 	add.w	sl, sp, #380	; 0x17c
     bc4:	9834      	ldr	r0, [sp, #208]	; 0xd0
     bc6:	4659      	mov	r1, fp
     bc8:	905f      	str	r0, [sp, #380]	; 0x17c
     bca:	2004      	movs	r0, #4
     bcc:	9535      	str	r5, [sp, #212]	; 0xd4
     bce:	f8cd a0d0 	str.w	sl, [sp, #208]	; 0xd0
     bd2:	f8cd 9170 	str.w	r9, [sp, #368]	; 0x170
     bd6:	df00      	svc	0
     bd8:	980b      	ldr	r0, [sp, #44]	; 0x2c
     bda:	4659      	mov	r1, fp
     bdc:	9034      	str	r0, [sp, #208]	; 0xd0
     bde:	f8cd 80d8 	str.w	r8, [sp, #216]	; 0xd8
     be2:	9834      	ldr	r0, [sp, #208]	; 0xd0
     be4:	905f      	str	r0, [sp, #380]	; 0x17c
     be6:	2004      	movs	r0, #4
     be8:	e9cd a534 	strd	sl, r5, [sp, #208]	; 0xd0
     bec:	f8cd 9170 	str.w	r9, [sp, #368]	; 0x170
     bf0:	df00      	svc	0
     bf2:	e025      	b.n	c40 <iot_image::board::edge::common::run+0x6f8>
     bf4:	f64f 7000 	movw	r0, #65280	; 0xff00
     bf8:	4659      	mov	r1, fp
     bfa:	f2c0 00ff 	movt	r0, #255	; 0xff
     bfe:	4005      	ands	r5, r0
     c00:	ea45 600a 	orr.w	r0, r5, sl, lsl #24
     c04:	f50d 7abe 	add.w	sl, sp, #380	; 0x17c
     c08:	f040 0029 	orr.w	r0, r0, #41	; 0x29
     c0c:	9034      	str	r0, [sp, #208]	; 0xd0
     c0e:	f8cd 80d8 	str.w	r8, [sp, #216]	; 0xd8
     c12:	9834      	ldr	r0, [sp, #208]	; 0xd0
     c14:	905f      	str	r0, [sp, #380]	; 0x17c
     c16:	2004      	movs	r0, #4
     c18:	9035      	str	r0, [sp, #212]	; 0xd4
     c1a:	f8cd a0d0 	str.w	sl, [sp, #208]	; 0xd0
     c1e:	f8cd 9170 	str.w	r9, [sp, #368]	; 0x170
     c22:	df00      	svc	0
     c24:	f045 002a 	orr.w	r0, r5, #42	; 0x2a
     c28:	9034      	str	r0, [sp, #208]	; 0xd0
     c2a:	f8cd 80d8 	str.w	r8, [sp, #216]	; 0xd8
     c2e:	4659      	mov	r1, fp
     c30:	9834      	ldr	r0, [sp, #208]	; 0xd0
     c32:	905f      	str	r0, [sp, #380]	; 0x17c
     c34:	2004      	movs	r0, #4
     c36:	e9cd a034 	strd	sl, r0, [sp, #208]	; 0xd0
     c3a:	f8cd 9170 	str.w	r9, [sp, #368]	; 0x170
     c3e:	df00      	svc	0
     c40:	9a09      	ldr	r2, [sp, #36]	; 0x24
     c42:	a832      	add	r0, sp, #200	; 0xc8
     c44:	920b      	str	r2, [sp, #44]	; 0x2c
     c46:	9608      	str	r6, [sp, #32]
     c48:	e516      	b.n	678 <iot_image::board::edge::common::run+0x130>
     c4a:	2102      	movs	r1, #2
     c4c:	f000 f83e 	bl	ccc <core::panicking::panic_bounds_check>
     c50:	f640 70be 	movw	r0, #4030	; 0xfbe
     c54:	2109      	movs	r1, #9
     c56:	f2c0 0000 	movt	r0, #0
     c5a:	f000 f84c 	bl	cf6 <core::option::expect_failed>
     c5e:	2000      	movs	r0, #0
     c60:	f1a7 01ba 	sub.w	r1, r7, #186	; 0xba
     c64:	9034      	str	r0, [sp, #208]	; 0xd0
     c66:	a858      	add	r0, sp, #352	; 0x160
     c68:	aa34      	add	r2, sp, #208	; 0xd0
     c6a:	f7ff fa39 	bl	e0 <core::panicking::assert_failed>
     c6e:	f241 001f 	movw	r0, #4127	; 0x101f
     c72:	211e      	movs	r1, #30
     c74:	f2c0 0000 	movt	r0, #0
     c78:	f000 f83d 	bl	cf6 <core::option::expect_failed>
     c7c:	f640 70c7 	movw	r0, #4039	; 0xfc7
     c80:	211e      	movs	r1, #30
     c82:	f2c0 0000 	movt	r0, #0
     c86:	f000 f836 	bl	cf6 <core::option::expect_failed>
     c8a:	f000 f82b 	bl	ce4 <core::option::unwrap_failed>
