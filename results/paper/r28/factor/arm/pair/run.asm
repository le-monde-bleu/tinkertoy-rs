 548:	b580      	push	{r7, lr}
 54a:	466f      	mov	r7, sp
 54c:	b0c4      	sub	sp, #272	; 0x110
 54e:	f240 051c 	movw	r5, #28
 552:	2000      	movs	r0, #0
 554:	f827 0cee 	strh.w	r0, [r7, #-238]
 558:	f2c2 0500 	movt	r5, #8192	; 0x2000
 55c:	6828      	ldr	r0, [r5, #0]
 55e:	1c41      	adds	r1, r0, #1
 560:	f080 8394 	bcs.w	c8c <iot_image::board::edge::common::run+0x744>
 564:	e855 4f00 	ldrex	r4, [r5]
 568:	4284      	cmp	r4, r0
 56a:	d108      	bne.n	57e <iot_image::board::edge::common::run+0x36>
 56c:	e845 1000 	strex	r0, r1, [r5]
 570:	2800      	cmp	r0, #0
 572:	f04f 0000 	mov.w	r0, #0
 576:	bf08      	it	eq
 578:	f04f 30ff 	moveq.w	r0, #4294967295
 57c:	e002      	b.n	584 <iot_image::board::edge::common::run+0x3c>
 57e:	2000      	movs	r0, #0
 580:	f3bf 8f2f 	clrex
 584:	07c0      	lsls	r0, r0, #31
 586:	4620      	mov	r0, r4
 588:	d0e9      	beq.n	55e <iot_image::board::edge::common::run+0x16>
 58a:	a83f      	add	r0, sp, #252	; 0xfc
 58c:	a909      	add	r1, sp, #36	; 0x24
 58e:	3003      	adds	r0, #3
 590:	220a      	movs	r2, #10
 592:	f000 fc24 	bl	dde <__aeabi_memcpy>
 596:	6828      	ldr	r0, [r5, #0]
 598:	1c41      	adds	r1, r0, #1
 59a:	f080 8377 	bcs.w	c8c <iot_image::board::edge::common::run+0x744>
 59e:	e855 6f00 	ldrex	r6, [r5]
 5a2:	4286      	cmp	r6, r0
 5a4:	d108      	bne.n	5b8 <iot_image::board::edge::common::run+0x70>
 5a6:	e845 1000 	strex	r0, r1, [r5]
 5aa:	2800      	cmp	r0, #0
 5ac:	f04f 0000 	mov.w	r0, #0
 5b0:	bf08      	it	eq
 5b2:	f04f 30ff 	moveq.w	r0, #4294967295
 5b6:	e002      	b.n	5be <iot_image::board::edge::common::run+0x76>
 5b8:	2000      	movs	r0, #0
 5ba:	f3bf 8f2f 	clrex
 5be:	07c0      	lsls	r0, r0, #31
 5c0:	4630      	mov	r0, r6
 5c2:	d0e9      	beq.n	598 <iot_image::board::edge::common::run+0x50>
 5c4:	f10d 0be4 	add.w	fp, sp, #228	; 0xe4
 5c8:	ad09      	add	r5, sp, #36	; 0x24
 5ca:	f10b 0003 	add.w	r0, fp, #3
 5ce:	220a      	movs	r2, #10
 5d0:	4629      	mov	r1, r5
 5d2:	f000 fc04 	bl	dde <__aeabi_memcpy>
 5d6:	f10d 0afc 	add.w	sl, sp, #252	; 0xfc
 5da:	f105 0025 	add.w	r0, r5, #37	; 0x25
 5de:	220d      	movs	r2, #13
 5e0:	4651      	mov	r1, sl
 5e2:	f000 fbfc 	bl	dde <__aeabi_memcpy>
 5e6:	f04f 0900 	mov.w	r9, #0
 5ea:	f105 007d 	add.w	r0, r5, #125	; 0x7d
 5ee:	e9cd 9625 	strd	r9, r6, [sp, #148]	; 0x94
 5f2:	2602      	movs	r6, #2
 5f4:	4659      	mov	r1, fp
 5f6:	220d      	movs	r2, #13
 5f8:	e9cd 940f 	strd	r9, r4, [sp, #60]	; 0x3c
 5fc:	f1a7 04ee 	sub.w	r4, r7, #238	; 0xee
 600:	f88d 90a0 	strb.w	r9, [sp, #160]	; 0xa0
 604:	f8cd 909c 	str.w	r9, [sp, #156]	; 0x9c
 608:	f8cd 9088 	str.w	r9, [sp, #136]	; 0x88
 60c:	f8cd 907c 	str.w	r9, [sp, #124]	; 0x7c
 610:	f8cd 9076 	str.w	r9, [sp, #118]	; 0x76
 614:	f88d 9074 	strb.w	r9, [sp, #116]	; 0x74
 618:	f8cd 9068 	str.w	r9, [sp, #104]	; 0x68
 61c:	f8cd 905c 	str.w	r9, [sp, #92]	; 0x5c
 620:	f88d 6056 	strb.w	r6, [sp, #86]	; 0x56
 624:	f88d 9048 	strb.w	r9, [sp, #72]	; 0x48
 628:	f8cd 9044 	str.w	r9, [sp, #68]	; 0x44
 62c:	f8cd 9030 	str.w	r9, [sp, #48]	; 0x30
 630:	f8cd 9024 	str.w	r9, [sp, #36]	; 0x24
 634:	9416      	str	r4, [sp, #88]	; 0x58
 636:	f000 fbd2 	bl	dde <__aeabi_memcpy>
 63a:	1c60      	adds	r0, r4, #1
 63c:	902c      	str	r0, [sp, #176]	; 0xb0
 63e:	f105 0852 	add.w	r8, r5, #82	; 0x52
 642:	2202      	movs	r2, #2
 644:	a836      	add	r0, sp, #216	; 0xd8
 646:	a937      	add	r1, sp, #220	; 0xdc
 648:	f88d 60ae 	strb.w	r6, [sp, #174]	; 0xae
 64c:	9207      	str	r2, [sp, #28]
 64e:	2200      	movs	r2, #0
 650:	f8ad 90d4 	strh.w	r9, [sp, #212]	; 0xd4
 654:	f8cd 90ce 	str.w	r9, [sp, #206]	; 0xce
 658:	f88d 90cc 	strb.w	r9, [sp, #204]	; 0xcc
 65c:	f8cd 90c0 	str.w	r9, [sp, #192]	; 0xc0
 660:	f8cd 90b4 	str.w	r9, [sp, #180]	; 0xb4
 664:	e9cd 9936 	strd	r9, r9, [sp, #216]	; 0xd8
 668:	f8ad 90e0 	strh.w	r9, [sp, #224]	; 0xe0
 66c:	9205      	str	r2, [sp, #20]
 66e:	e9cd 2200 	strd	r2, r2, [sp]
 672:	f8cd 8010 	str.w	r8, [sp, #16]
 676:	eb00 0046 	add.w	r0, r0, r6, lsl #1
 67a:	9003      	str	r0, [sp, #12]
 67c:	9801      	ldr	r0, [sp, #4]
 67e:	3801      	subs	r0, #1
 680:	f000 0003 	and.w	r0, r0, #3
 684:	4408      	add	r0, r1
 686:	9002      	str	r0, [sp, #8]
 688:	9306      	str	r3, [sp, #24]
 68a:	f8cd 90ec 	str.w	r9, [sp, #236]	; 0xec
 68e:	4651      	mov	r1, sl
 690:	e9cd 9939 	strd	r9, r9, [sp, #228]	; 0xe4
 694:	2003      	movs	r0, #3
 696:	f8cd b0fc 	str.w	fp, [sp, #252]	; 0xfc
 69a:	df00      	svc	0
 69c:	2800      	cmp	r0, #0
 69e:	d0f4      	beq.n	68a <iot_image::board::edge::common::run+0x142>
 6a0:	4604      	mov	r4, r0
 6a2:	f44f 407f 	mov.w	r0, #65280	; 0xff00
 6a6:	ea00 2014 	and.w	r0, r0, r4, lsr #8
 6aa:	b2a1      	uxth	r1, r4
 6ac:	ea40 2511 	orr.w	r5, r0, r1, lsr #8
 6b0:	b2e2      	uxtb	r2, r4
 6b2:	ea4f 6c14 	mov.w	ip, r4, lsr #24
 6b6:	2a07      	cmp	r2, #7
 6b8:	f000 80af 	beq.w	81a <iot_image::board::edge::common::run+0x2d2>
 6bc:	2a08      	cmp	r2, #8
 6be:	f000 807a 	beq.w	7b6 <iot_image::board::edge::common::run+0x26e>
 6c2:	2a09      	cmp	r2, #9
 6c4:	bf08      	it	eq
 6c6:	ebb9 6f14 	cmpeq.w	r9, r4, lsr #24
 6ca:	f040 80e1 	bne.w	890 <iot_image::board::edge::common::run+0x348>
 6ce:	9807      	ldr	r0, [sp, #28]
 6d0:	b2c0      	uxtb	r0, r0
 6d2:	2802      	cmp	r0, #2
 6d4:	bf1c      	itt	ne
 6d6:	9806      	ldrne	r0, [sp, #24]
 6d8:	f010 0001 	andsne.w	r0, r0, #1
 6dc:	f000 80d8 	beq.w	890 <iot_image::board::edge::common::run+0x348>
 6e0:	9805      	ldr	r0, [sp, #20]
 6e2:	4285      	cmp	r5, r0
 6e4:	f040 80d4 	bne.w	890 <iot_image::board::edge::common::run+0x348>
 6e8:	aa37      	add	r2, sp, #220	; 0xdc
 6ea:	2600      	movs	r6, #0
 6ec:	2000      	movs	r0, #0
 6ee:	5c11      	ldrb	r1, [r2, r0]
 6f0:	3001      	adds	r0, #1
 6f2:	2804      	cmp	r0, #4
 6f4:	440e      	add	r6, r1
 6f6:	d1fa      	bne.n	6ee <iot_image::board::edge::common::run+0x1a6>
 6f8:	f8bd 10e0 	ldrh.w	r1, [sp, #224]	; 0xe0
 6fc:	b2b0      	uxth	r0, r6
 6fe:	f827 6c2e 	strh.w	r6, [r7, #-46]
 702:	4281      	cmp	r1, r0
 704:	f040 82c7 	bne.w	c96 <iot_image::board::edge::common::run+0x74e>
 708:	f8cd 90ec 	str.w	r9, [sp, #236]	; 0xec
 70c:	4651      	mov	r1, sl
 70e:	e9cd 9939 	strd	r9, r9, [sp, #228]	; 0xe4
 712:	200a      	movs	r0, #10
 714:	f8cd b0fc 	str.w	fp, [sp, #252]	; 0xfc
 718:	df00      	svc	0
 71a:	2800      	cmp	r0, #0
 71c:	f000 82c3 	beq.w	ca6 <iot_image::board::edge::common::run+0x75e>
 720:	4605      	mov	r5, r0
 722:	f64f 7000 	movw	r0, #65280	; 0xff00
 726:	f2c0 00ff 	movt	r0, #255	; 0xff
 72a:	4651      	mov	r1, sl
 72c:	4020      	ands	r0, r4
 72e:	9006      	str	r0, [sp, #24]
 730:	f040 002d 	orr.w	r0, r0, #45	; 0x2d
 734:	9039      	str	r0, [sp, #228]	; 0xe4
 736:	2400      	movs	r4, #0
 738:	f8cd b0fc 	str.w	fp, [sp, #252]	; 0xfc
 73c:	9839      	ldr	r0, [sp, #228]	; 0xe4
 73e:	9043      	str	r0, [sp, #268]	; 0x10c
 740:	2004      	movs	r0, #4
 742:	903a      	str	r0, [sp, #232]	; 0xe8
 744:	a843      	add	r0, sp, #268	; 0x10c
 746:	9039      	str	r0, [sp, #228]	; 0xe4
 748:	2004      	movs	r0, #4
 74a:	943b      	str	r4, [sp, #236]	; 0xec
 74c:	df00      	svc	0
 74e:	9539      	str	r5, [sp, #228]	; 0xe4
 750:	ad43      	add	r5, sp, #268	; 0x10c
 752:	943b      	str	r4, [sp, #236]	; 0xec
 754:	4651      	mov	r1, sl
 756:	9839      	ldr	r0, [sp, #228]	; 0xe4
 758:	9043      	str	r0, [sp, #268]	; 0x10c
 75a:	2004      	movs	r0, #4
 75c:	903a      	str	r0, [sp, #232]	; 0xe8
 75e:	9539      	str	r5, [sp, #228]	; 0xe4
 760:	f8cd b0fc 	str.w	fp, [sp, #252]	; 0xfc
 764:	df00      	svc	0
 766:	943b      	str	r4, [sp, #236]	; 0xec
 768:	e9cd 4439 	strd	r4, r4, [sp, #228]	; 0xe4
 76c:	4651      	mov	r1, sl
 76e:	f8cd b0fc 	str.w	fp, [sp, #252]	; 0xfc
 772:	2007      	movs	r0, #7
 774:	df00      	svc	0
 776:	9039      	str	r0, [sp, #228]	; 0xe4
 778:	943b      	str	r4, [sp, #236]	; 0xec
 77a:	4651      	mov	r1, sl
 77c:	9839      	ldr	r0, [sp, #228]	; 0xe4
 77e:	9043      	str	r0, [sp, #268]	; 0x10c
 780:	2004      	movs	r0, #4
 782:	e9cd 5039 	strd	r5, r0, [sp, #228]	; 0xe4
 786:	f8cd b0fc 	str.w	fp, [sp, #252]	; 0xfc
 78a:	df00      	svc	0
 78c:	f026 0003 	bic.w	r0, r6, #3
 790:	9906      	ldr	r1, [sp, #24]
 792:	ea41 5080 	orr.w	r0, r1, r0, lsl #22
 796:	4651      	mov	r1, sl
 798:	f040 002c 	orr.w	r0, r0, #44	; 0x2c
 79c:	9039      	str	r0, [sp, #228]	; 0xe4
 79e:	943b      	str	r4, [sp, #236]	; 0xec
 7a0:	9839      	ldr	r0, [sp, #228]	; 0xe4
 7a2:	9043      	str	r0, [sp, #268]	; 0x10c
 7a4:	2000      	movs	r0, #0
 7a6:	9006      	str	r0, [sp, #24]
 7a8:	2004      	movs	r0, #4
 7aa:	e9cd 5039 	strd	r5, r0, [sp, #228]	; 0xe4
 7ae:	f8cd b0fc 	str.w	fp, [sp, #252]	; 0xfc
 7b2:	df00      	svc	0
 7b4:	e769      	b.n	68a <iot_image::board::edge::common::run+0x142>
 7b6:	9807      	ldr	r0, [sp, #28]
 7b8:	b2c1      	uxtb	r1, r0
 7ba:	2902      	cmp	r1, #2
 7bc:	d068      	beq.n	890 <iot_image::board::edge::common::run+0x348>
 7be:	9806      	ldr	r0, [sp, #24]
 7c0:	07c0      	lsls	r0, r0, #31
 7c2:	d165      	bne.n	890 <iot_image::board::edge::common::run+0x348>
 7c4:	9805      	ldr	r0, [sp, #20]
 7c6:	4285      	cmp	r5, r0
 7c8:	bf08      	it	eq
 7ca:	4561      	cmpeq	r1, ip
 7cc:	d160      	bne.n	890 <iot_image::board::edge::common::run+0x348>
 7ce:	9a03      	ldr	r2, [sp, #12]
 7d0:	7811      	ldrb	r1, [r2, #0]
 7d2:	7850      	ldrb	r0, [r2, #1]
 7d4:	2901      	cmp	r1, #1
 7d6:	f882 9000 	strb.w	r9, [r2]
 7da:	d104      	bne.n	7e6 <iot_image::board::edge::common::run+0x29e>
 7dc:	9902      	ldr	r1, [sp, #8]
 7de:	7809      	ldrb	r1, [r1, #0]
 7e0:	4288      	cmp	r0, r1
 7e2:	f000 81a3 	beq.w	b2c <iot_image::board::edge::common::run+0x5e4>
 7e6:	f64f 7000 	movw	r0, #65280	; 0xff00
 7ea:	21ff      	movs	r1, #255	; 0xff
 7ec:	f2c0 00ff 	movt	r0, #255	; 0xff
 7f0:	f2c0 7100 	movt	r1, #1792	; 0x700
 7f4:	4020      	ands	r0, r4
 7f6:	4408      	add	r0, r1
 7f8:	4651      	mov	r1, sl
 7fa:	f100 7080 	add.w	r0, r0, #16777216	; 0x1000000
 7fe:	9039      	str	r0, [sp, #228]	; 0xe4
 800:	f8cd 90ec 	str.w	r9, [sp, #236]	; 0xec
 804:	9839      	ldr	r0, [sp, #228]	; 0xe4
 806:	9043      	str	r0, [sp, #268]	; 0x10c
 808:	2004      	movs	r0, #4
 80a:	903a      	str	r0, [sp, #232]	; 0xe8
 80c:	a843      	add	r0, sp, #268	; 0x10c
 80e:	9039      	str	r0, [sp, #228]	; 0xe4
 810:	2004      	movs	r0, #4
 812:	f8cd b0fc 	str.w	fp, [sp, #252]	; 0xfc
 816:	df00      	svc	0
 818:	e737      	b.n	68a <iot_image::board::edge::common::run+0x142>
 81a:	9807      	ldr	r0, [sp, #28]
 81c:	b2c0      	uxtb	r0, r0
 81e:	2802      	cmp	r0, #2
 820:	d136      	bne.n	890 <iot_image::board::edge::common::run+0x348>
 822:	ab36      	add	r3, sp, #216	; 0xd8
 824:	21b0      	movs	r1, #176	; 0xb0
 826:	4640      	mov	r0, r8
 828:	b1c1      	cbz	r1, 85c <iot_image::board::edge::common::run+0x314>
 82a:	f830 2b58 	ldrh.w	r2, [r0], #88
 82e:	3958      	subs	r1, #88	; 0x58
 830:	42aa      	cmp	r2, r5
 832:	d1f9      	bne.n	828 <iot_image::board::edge::common::run+0x2e0>
 834:	f810 1c5a 	ldrb.w	r1, [r0, #-90]
 838:	2901      	cmp	r1, #1
 83a:	d10f      	bne.n	85c <iot_image::board::edge::common::run+0x314>
 83c:	f810 8c59 	ldrb.w	r8, [r0, #-89]
 840:	f1b8 0f7d 	cmp.w	r8, #125	; 0x7d
 844:	d80a      	bhi.n	85c <iot_image::board::edge::common::run+0x314>
 846:	2600      	movs	r6, #0
 848:	2104      	movs	r1, #4
 84a:	f813 2016 	ldrb.w	r2, [r3, r6, lsl #1]
 84e:	2a01      	cmp	r2, #1
 850:	f040 8190 	bne.w	b74 <iot_image::board::edge::common::run+0x62c>
 854:	3902      	subs	r1, #2
 856:	f106 0601 	add.w	r6, r6, #1
 85a:	d1f6      	bne.n	84a <iot_image::board::edge::common::run+0x302>
 85c:	f64f 7000 	movw	r0, #65280	; 0xff00
 860:	21ff      	movs	r1, #255	; 0xff
 862:	f2c0 00ff 	movt	r0, #255	; 0xff
 866:	f2c0 7100 	movt	r1, #1792	; 0x700
 86a:	4020      	ands	r0, r4
 86c:	4308      	orrs	r0, r1
 86e:	9039      	str	r0, [sp, #228]	; 0xe4
 870:	f8cd 90ec 	str.w	r9, [sp, #236]	; 0xec
 874:	4651      	mov	r1, sl
 876:	9839      	ldr	r0, [sp, #228]	; 0xe4
 878:	9043      	str	r0, [sp, #268]	; 0x10c
 87a:	2004      	movs	r0, #4
 87c:	903a      	str	r0, [sp, #232]	; 0xe8
 87e:	a843      	add	r0, sp, #268	; 0x10c
 880:	9039      	str	r0, [sp, #228]	; 0xe4
 882:	2004      	movs	r0, #4
 884:	f8cd b0fc 	str.w	fp, [sp, #252]	; 0xfc
 888:	df00      	svc	0
 88a:	f8dd 8010 	ldr.w	r8, [sp, #16]
 88e:	e6fc      	b.n	68a <iot_image::board::edge::common::run+0x142>
 890:	2d00      	cmp	r5, #0
 892:	f000 8108 	beq.w	aa6 <iot_image::board::edge::common::run+0x55e>
 896:	2a01      	cmp	r2, #1
 898:	d140      	bne.n	91c <iot_image::board::edge::common::run+0x3d4>
 89a:	f8bd 10d4 	ldrh.w	r1, [sp, #212]	; 0xd4
 89e:	f64f 70ff 	movw	r0, #65535	; 0xffff
 8a2:	22ff      	movs	r2, #255	; 0xff
 8a4:	4281      	cmp	r1, r0
 8a6:	f000 80ff 	beq.w	aa8 <iot_image::board::edge::common::run+0x560>
 8aa:	3101      	adds	r1, #1
 8ac:	42a9      	cmp	r1, r5
 8ae:	bf08      	it	eq
 8b0:	ebb9 6f54 	cmpeq.w	r9, r4, lsr #25
 8b4:	f040 80f8 	bne.w	aa8 <iot_image::board::edge::common::run+0x560>
 8b8:	a809      	add	r0, sp, #36	; 0x24
 8ba:	2158      	movs	r1, #88	; 0x58
 8bc:	fb0c 0001 	mla	r0, ip, r1, r0
 8c0:	f8b0 1052 	ldrh.w	r1, [r0, #82]	; 0x52
 8c4:	2900      	cmp	r1, #0
 8c6:	f040 80ef 	bne.w	aa8 <iot_image::board::edge::common::run+0x560>
 8ca:	f890 1032 	ldrb.w	r1, [r0, #50]	; 0x32
 8ce:	2902      	cmp	r1, #2
 8d0:	bf04      	itt	eq
 8d2:	f890 1024 	ldrbeq.w	r1, [r0, #36]	; 0x24
 8d6:	2900      	cmpeq	r1, #0
 8d8:	f040 80e6 	bne.w	aa8 <iot_image::board::edge::common::run+0x560>
 8dc:	6a01      	ldr	r1, [r0, #32]
 8de:	3101      	adds	r1, #1
 8e0:	f000 80e2 	beq.w	aa8 <iot_image::board::edge::common::run+0x560>
 8e4:	6b43      	ldr	r3, [r0, #52]	; 0x34
 8e6:	2601      	movs	r6, #1
 8e8:	69c2      	ldr	r2, [r0, #28]
 8ea:	2b00      	cmp	r3, #0
 8ec:	f880 6024 	strb.w	r6, [r0, #36]	; 0x24
 8f0:	6201      	str	r1, [r0, #32]
 8f2:	f8c0 9034 	str.w	r9, [r0, #52]	; 0x34
 8f6:	f000 81dd 	beq.w	cb4 <iot_image::board::edge::common::run+0x76c>
 8fa:	f883 9000 	strb.w	r9, [r3]
 8fe:	f8a0 9054 	strh.w	r9, [r0, #84]	; 0x54
 902:	f8a0 5052 	strh.w	r5, [r0, #82]	; 0x52
 906:	e9c0 320e 	strd	r3, r2, [r0, #56]	; 0x38
 90a:	6401      	str	r1, [r0, #64]	; 0x40
 90c:	f880 9032 	strb.w	r9, [r0, #50]	; 0x32
 910:	8606      	strh	r6, [r0, #48]	; 0x30
 912:	e9c0 210a 	strd	r2, r1, [r0, #40]	; 0x28
 916:	f8ad 50d4 	strh.w	r5, [sp, #212]	; 0xd4
 91a:	e104      	b.n	b26 <iot_image::board::edge::common::run+0x5de>
 91c:	23b0      	movs	r3, #176	; 0xb0
 91e:	4641      	mov	r1, r8
 920:	2b00      	cmp	r3, #0
 922:	f000 80c0 	beq.w	aa6 <iot_image::board::edge::common::run+0x55e>
 926:	460e      	mov	r6, r1
 928:	f101 0058 	add.w	r0, r1, #88	; 0x58
 92c:	f836 1952 	ldrh.w	r1, [r6], #-82
 930:	3b58      	subs	r3, #88	; 0x58
 932:	42a9      	cmp	r1, r5
 934:	4601      	mov	r1, r0
 936:	d1f3      	bne.n	920 <iot_image::board::edge::common::run+0x3d8>
 938:	1e91      	subs	r1, r2, #2
 93a:	2904      	cmp	r1, #4
 93c:	f200 80b3 	bhi.w	aa6 <iot_image::board::edge::common::run+0x55e>
 940:	e8df f001 	tbb	[pc, r1]
 944:	49267403 	.word	0x49267403
 948:	0017      	.short	0x0017
 94a:	0e60      	lsrs	r0, r4, #25
 94c:	22ff      	movs	r2, #255	; 0xff
 94e:	283e      	cmp	r0, #62	; 0x3e
 950:	f200 80aa 	bhi.w	aa8 <iot_image::board::edge::common::run+0x560>
 954:	f896 0054 	ldrb.w	r0, [r6, #84]	; 0x54
 958:	07c0      	lsls	r0, r0, #31
 95a:	f040 80a5 	bne.w	aa8 <iot_image::board::edge::common::run+0x560>
 95e:	6bb1      	ldr	r1, [r6, #56]	; 0x38
 960:	2900      	cmp	r1, #0
 962:	f000 80a1 	beq.w	aa8 <iot_image::board::edge::common::run+0x560>
 966:	2001      	movs	r0, #1
 968:	f881 c000 	strb.w	ip, [r1]
 96c:	f886 0054 	strb.w	r0, [r6, #84]	; 0x54
 970:	e071      	b.n	a56 <iot_image::board::edge::common::run+0x50e>
 972:	f896 0032 	ldrb.w	r0, [r6, #50]	; 0x32
 976:	2802      	cmp	r0, #2
 978:	f000 8095 	beq.w	aa6 <iot_image::board::edge::common::run+0x55e>
 97c:	f896 0030 	ldrb.w	r0, [r6, #48]	; 0x30
 980:	f886 9030 	strb.w	r9, [r6, #48]	; 0x30
 984:	2801      	cmp	r0, #1
 986:	f040 808e 	bne.w	aa6 <iot_image::board::edge::common::run+0x55e>
 98a:	6b70      	ldr	r0, [r6, #52]	; 0x34
 98c:	b9e8      	cbnz	r0, 9ca <iot_image::board::edge::common::run+0x482>
 98e:	e062      	b.n	a56 <iot_image::board::edge::common::run+0x50e>
 990:	f106 0244 	add.w	r2, r6, #68	; 0x44
 994:	ca07      	ldmia	r2, {r0, r1, r2}
 996:	2800      	cmp	r0, #0
 998:	f8c6 9044 	str.w	r9, [r6, #68]	; 0x44
 99c:	f000 8083 	beq.w	aa6 <iot_image::board::edge::common::run+0x55e>
 9a0:	f896 3032 	ldrb.w	r3, [r6, #50]	; 0x32
 9a4:	2b02      	cmp	r3, #2
 9a6:	f000 816a 	beq.w	c7e <iot_image::board::edge::common::run+0x736>
 9aa:	6ab3      	ldr	r3, [r6, #40]	; 0x28
 9ac:	428b      	cmp	r3, r1
 9ae:	f040 8166 	bne.w	c7e <iot_image::board::edge::common::run+0x736>
 9b2:	6af1      	ldr	r1, [r6, #44]	; 0x2c
 9b4:	4291      	cmp	r1, r2
 9b6:	bf04      	itt	eq
 9b8:	6b71      	ldreq	r1, [r6, #52]	; 0x34
 9ba:	2900      	cmpeq	r1, #0
 9bc:	f040 815f 	bne.w	c7e <iot_image::board::edge::common::run+0x736>
 9c0:	6370      	str	r0, [r6, #52]	; 0x34
 9c2:	f896 0030 	ldrb.w	r0, [r6, #48]	; 0x30
 9c6:	2800      	cmp	r0, #0
 9c8:	d145      	bne.n	a56 <iot_image::board::edge::common::run+0x50e>
 9ca:	2002      	movs	r0, #2
 9cc:	f886 9024 	strb.w	r9, [r6, #36]	; 0x24
 9d0:	f886 0032 	strb.w	r0, [r6, #50]	; 0x32
 9d4:	e03f      	b.n	a56 <iot_image::board::edge::common::run+0x50e>
 9d6:	f896 0054 	ldrb.w	r0, [r6, #84]	; 0x54
 9da:	2800      	cmp	r0, #0
 9dc:	d063      	beq.n	aa6 <iot_image::board::edge::common::run+0x55e>
 9de:	f896 0055 	ldrb.w	r0, [r6, #85]	; 0x55
 9e2:	2800      	cmp	r0, #0
 9e4:	d15f      	bne.n	aa6 <iot_image::board::edge::common::run+0x55e>
 9e6:	f896 0032 	ldrb.w	r0, [r6, #50]	; 0x32
 9ea:	2802      	cmp	r0, #2
 9ec:	d05b      	beq.n	aa6 <iot_image::board::edge::common::run+0x55e>
 9ee:	69b0      	ldr	r0, [r6, #24]
 9f0:	2801      	cmp	r0, #1
 9f2:	f200 814d 	bhi.w	c90 <iot_image::board::edge::common::run+0x748>
 9f6:	eb00 0140 	add.w	r1, r0, r0, lsl #1
 9fa:	f856 1021 	ldr.w	r1, [r6, r1, lsl #2]
 9fe:	2900      	cmp	r1, #0
 a00:	bf18      	it	ne
 a02:	f1c0 0001 	rsbne	r0, r0, #1
 a06:	eb00 0040 	add.w	r0, r0, r0, lsl #1
 a0a:	f856 1020 	ldr.w	r1, [r6, r0, lsl #2]
 a0e:	2900      	cmp	r1, #0
 a10:	d149      	bne.n	aa6 <iot_image::board::edge::common::run+0x55e>
 a12:	e9d6 120a 	ldrd	r1, r2, [r6, #40]	; 0x28
 a16:	eb06 0080 	add.w	r0, r6, r0, lsl #2
 a1a:	2301      	movs	r3, #1
 a1c:	6082      	str	r2, [r0, #8]
 a1e:	e9c0 3100 	strd	r3, r1, [r0]
 a22:	f886 3055 	strb.w	r3, [r6, #85]	; 0x55
 a26:	f886 3031 	strb.w	r3, [r6, #49]	; 0x31
 a2a:	e014      	b.n	a56 <iot_image::board::edge::common::run+0x50e>
 a2c:	f896 0054 	ldrb.w	r0, [r6, #84]	; 0x54
 a30:	b940      	cbnz	r0, a44 <iot_image::board::edge::common::run+0x4fc>
 a32:	f896 0032 	ldrb.w	r0, [r6, #50]	; 0x32
 a36:	22ff      	movs	r2, #255	; 0xff
 a38:	2802      	cmp	r0, #2
 a3a:	d035      	beq.n	aa8 <iot_image::board::edge::common::run+0x560>
 a3c:	f896 0030 	ldrb.w	r0, [r6, #48]	; 0x30
 a40:	07c0      	lsls	r0, r0, #31
 a42:	d131      	bne.n	aa8 <iot_image::board::edge::common::run+0x560>
 a44:	f106 0238 	add.w	r2, r6, #56	; 0x38
 a48:	ca07      	ldmia	r2, {r0, r1, r2}
 a4a:	f8c6 9038 	str.w	r9, [r6, #56]	; 0x38
 a4e:	b350      	cbz	r0, aa6 <iot_image::board::edge::common::run+0x55e>
 a50:	f106 0344 	add.w	r3, r6, #68	; 0x44
 a54:	c307      	stmia	r3!, {r0, r1, r2}
 a56:	69b0      	ldr	r0, [r6, #24]
 a58:	2801      	cmp	r0, #1
 a5a:	f200 8119 	bhi.w	c90 <iot_image::board::edge::common::run+0x748>
 a5e:	eb00 0040 	add.w	r0, r0, r0, lsl #1
 a62:	f856 1020 	ldr.w	r1, [r6, r0, lsl #2]
 a66:	f846 9020 	str.w	r9, [r6, r0, lsl #2]
 a6a:	07c9      	lsls	r1, r1, #31
 a6c:	d034      	beq.n	ad8 <iot_image::board::edge::common::run+0x590>
 a6e:	eb06 0080 	add.w	r0, r6, r0, lsl #2
 a72:	e9d0 1301 	ldrd	r1, r3, [r0, #4]
 a76:	4630      	mov	r0, r6
 a78:	f810 2f32 	ldrb.w	r2, [r0, #50]!
 a7c:	f850 5c1a 	ldr.w	r5, [r0, #-26]
 a80:	2a02      	cmp	r2, #2
 a82:	f1c5 0501 	rsb	r5, r5, #1
 a86:	f840 5c1a 	str.w	r5, [r0, #-26]
 a8a:	d047      	beq.n	b1c <iot_image::board::edge::common::run+0x5d4>
 a8c:	6ab5      	ldr	r5, [r6, #40]	; 0x28
 a8e:	42a9      	cmp	r1, r5
 a90:	bf04      	itt	eq
 a92:	6af1      	ldreq	r1, [r6, #44]	; 0x2c
 a94:	428b      	cmpeq	r3, r1
 a96:	d124      	bne.n	ae2 <iot_image::board::edge::common::run+0x59a>
 a98:	2101      	movs	r1, #1
 a9a:	f886 1032 	strb.w	r1, [r6, #50]	; 0x32
 a9e:	f896 1030 	ldrb.w	r1, [r6, #48]	; 0x30
 aa2:	bb19      	cbnz	r1, aec <iot_image::board::edge::common::run+0x5a4>
 aa4:	e02f      	b.n	b06 <iot_image::board::edge::common::run+0x5be>
 aa6:	22ff      	movs	r2, #255	; 0xff
 aa8:	f64f 7000 	movw	r0, #65280	; 0xff00
 aac:	b2d1      	uxtb	r1, r2
 aae:	f2c0 00ff 	movt	r0, #255	; 0xff
 ab2:	4020      	ands	r0, r4
 ab4:	ea40 6004 	orr.w	r0, r0, r4, lsl #24
 ab8:	4308      	orrs	r0, r1
 aba:	9039      	str	r0, [sp, #228]	; 0xe4
 abc:	f8cd 90ec 	str.w	r9, [sp, #236]	; 0xec
 ac0:	4651      	mov	r1, sl
 ac2:	9839      	ldr	r0, [sp, #228]	; 0xe4
 ac4:	9043      	str	r0, [sp, #268]	; 0x10c
 ac6:	2004      	movs	r0, #4
 ac8:	903a      	str	r0, [sp, #232]	; 0xe8
 aca:	a843      	add	r0, sp, #268	; 0x10c
 acc:	9039      	str	r0, [sp, #228]	; 0xe4
 ace:	2004      	movs	r0, #4
 ad0:	f8cd b0fc 	str.w	fp, [sp, #252]	; 0xfc
 ad4:	df00      	svc	0
 ad6:	e5d8      	b.n	68a <iot_image::board::edge::common::run+0x142>
 ad8:	4630      	mov	r0, r6
 ada:	f810 2f32 	ldrb.w	r2, [r0, #50]!
 ade:	2a02      	cmp	r2, #2
 ae0:	d01c      	beq.n	b1c <iot_image::board::edge::common::run+0x5d4>
 ae2:	f896 1030 	ldrb.w	r1, [r6, #48]	; 0x30
 ae6:	b171      	cbz	r1, b06 <iot_image::board::edge::common::run+0x5be>
 ae8:	07d0      	lsls	r0, r2, #31
 aea:	d01c      	beq.n	b26 <iot_image::board::edge::common::run+0x5de>
 aec:	6b70      	ldr	r0, [r6, #52]	; 0x34
 aee:	b1d0      	cbz	r0, b26 <iot_image::board::edge::common::run+0x5de>
 af0:	2102      	movs	r1, #2
 af2:	f886 9024 	strb.w	r9, [r6, #36]	; 0x24
 af6:	f886 1032 	strb.w	r1, [r6, #50]	; 0x32
 afa:	2101      	movs	r1, #1
 afc:	7800      	ldrb	r0, [r0, #0]
 afe:	f886 1050 	strb.w	r1, [r6, #80]	; 0x50
 b02:	2151      	movs	r1, #81	; 0x51
 b04:	e005      	b.n	b12 <iot_image::board::edge::common::run+0x5ca>
 b06:	6b71      	ldr	r1, [r6, #52]	; 0x34
 b08:	b169      	cbz	r1, b26 <iot_image::board::edge::common::run+0x5de>
 b0a:	2102      	movs	r1, #2
 b0c:	7001      	strb	r1, [r0, #0]
 b0e:	2000      	movs	r0, #0
 b10:	2124      	movs	r1, #36	; 0x24
 b12:	5470      	strb	r0, [r6, r1]
 b14:	f896 0032 	ldrb.w	r0, [r6, #50]	; 0x32
 b18:	2802      	cmp	r0, #2
 b1a:	d104      	bne.n	b26 <iot_image::board::edge::common::run+0x5de>
 b1c:	f896 0050 	ldrb.w	r0, [r6, #80]	; 0x50
 b20:	b908      	cbnz	r0, b26 <iot_image::board::edge::common::run+0x5de>
 b22:	f8a6 9052 	strh.w	r9, [r6, #82]	; 0x52
 b26:	f044 0280 	orr.w	r2, r4, #128	; 0x80
 b2a:	e7bd      	b.n	aa8 <iot_image::board::edge::common::run+0x560>
 b2c:	9800      	ldr	r0, [sp, #0]
 b2e:	f64f 7100 	movw	r1, #65280	; 0xff00
 b32:	9d07      	ldr	r5, [sp, #28]
 b34:	f2c0 01ff 	movt	r1, #255	; 0xff
 b38:	4021      	ands	r1, r4
 b3a:	4068      	eors	r0, r5
 b3c:	07c0      	lsls	r0, r0, #31
 b3e:	4628      	mov	r0, r5
 b40:	bf18      	it	ne
 b42:	f040 0002 	orrne.w	r0, r0, #2
 b46:	ea41 6000 	orr.w	r0, r1, r0, lsl #24
 b4a:	4651      	mov	r1, sl
 b4c:	f040 002e 	orr.w	r0, r0, #46	; 0x2e
 b50:	9039      	str	r0, [sp, #228]	; 0xe4
 b52:	f8cd 90ec 	str.w	r9, [sp, #236]	; 0xec
 b56:	9839      	ldr	r0, [sp, #228]	; 0xe4
 b58:	9043      	str	r0, [sp, #268]	; 0x10c
 b5a:	2004      	movs	r0, #4
 b5c:	903a      	str	r0, [sp, #232]	; 0xe8
 b5e:	a843      	add	r0, sp, #268	; 0x10c
 b60:	9039      	str	r0, [sp, #228]	; 0xe4
 b62:	2004      	movs	r0, #4
 b64:	f8cd b0fc 	str.w	fp, [sp, #252]	; 0xfc
 b68:	df00      	svc	0
 b6a:	9500      	str	r5, [sp, #0]
 b6c:	2002      	movs	r0, #2
 b6e:	9b06      	ldr	r3, [sp, #24]
 b70:	9007      	str	r0, [sp, #28]
 b72:	e589      	b.n	688 <iot_image::board::edge::common::run+0x140>
 b74:	2101      	movs	r1, #1
 b76:	aa37      	add	r2, sp, #220	; 0xdc
 b78:	f803 1016 	strb.w	r1, [r3, r6, lsl #1]
 b7c:	f1b8 0f4f 	cmp.w	r8, #79	; 0x4f
 b80:	9901      	ldr	r1, [sp, #4]
 b82:	f820 9c58 	strh.w	r9, [r0, #-88]
 b86:	f800 9c5a 	strb.w	r9, [r0, #-90]
 b8a:	eb03 0046 	add.w	r0, r3, r6, lsl #1
 b8e:	f812 c001 	ldrb.w	ip, [r2, r1]
 b92:	f880 8001 	strb.w	r8, [r0, #1]
 b96:	f8bd 00e0 	ldrh.w	r0, [sp, #224]	; 0xe0
 b9a:	f802 8001 	strb.w	r8, [r2, r1]
 b9e:	eba0 000c 	sub.w	r0, r0, ip
 ba2:	4440      	add	r0, r8
 ba4:	f8ad 00e0 	strh.w	r0, [sp, #224]	; 0xe0
 ba8:	f04f 0000 	mov.w	r0, #0
 bac:	bf88      	it	hi
 bae:	2001      	movhi	r0, #1
 bb0:	9006      	str	r0, [sp, #24]
 bb2:	1c48      	adds	r0, r1, #1
 bb4:	f1b8 0f4f 	cmp.w	r8, #79	; 0x4f
 bb8:	f000 0003 	and.w	r0, r0, #3
 bbc:	9001      	str	r0, [sp, #4]
 bbe:	d930      	bls.n	c22 <iot_image::board::edge::common::run+0x6da>
 bc0:	f64f 7000 	movw	r0, #65280	; 0xff00
 bc4:	e9cd 993a 	strd	r9, r9, [sp, #232]	; 0xe8
 bc8:	f2c0 00ff 	movt	r0, #255	; 0xff
 bcc:	4004      	ands	r4, r0
 bce:	f044 0009 	orr.w	r0, r4, #9
 bd2:	9039      	str	r0, [sp, #228]	; 0xe4
 bd4:	f8cd b0fc 	str.w	fp, [sp, #252]	; 0xfc
 bd8:	4651      	mov	r1, sl
 bda:	2001      	movs	r0, #1
 bdc:	df00      	svc	0
 bde:	9007      	str	r0, [sp, #28]
 be0:	ea44 6008 	orr.w	r0, r4, r8, lsl #24
 be4:	f04f 0804 	mov.w	r8, #4
 be8:	f040 0029 	orr.w	r0, r0, #41	; 0x29
 bec:	9039      	str	r0, [sp, #228]	; 0xe4
 bee:	f8cd 90ec 	str.w	r9, [sp, #236]	; 0xec
 bf2:	ac43      	add	r4, sp, #268	; 0x10c
 bf4:	9839      	ldr	r0, [sp, #228]	; 0xe4
 bf6:	4651      	mov	r1, sl
 bf8:	9043      	str	r0, [sp, #268]	; 0x10c
 bfa:	2004      	movs	r0, #4
 bfc:	f8cd 80e8 	str.w	r8, [sp, #232]	; 0xe8
 c00:	9439      	str	r4, [sp, #228]	; 0xe4
 c02:	f8cd b0fc 	str.w	fp, [sp, #252]	; 0xfc
 c06:	df00      	svc	0
 c08:	9807      	ldr	r0, [sp, #28]
 c0a:	4651      	mov	r1, sl
 c0c:	9039      	str	r0, [sp, #228]	; 0xe4
 c0e:	f8cd b0fc 	str.w	fp, [sp, #252]	; 0xfc
 c12:	9839      	ldr	r0, [sp, #228]	; 0xe4
 c14:	9043      	str	r0, [sp, #268]	; 0x10c
 c16:	a839      	add	r0, sp, #228	; 0xe4
 c18:	e880 0310 	stmia.w	r0, {r4, r8, r9}
 c1c:	2004      	movs	r0, #4
 c1e:	df00      	svc	0
 c20:	e025      	b.n	c6e <iot_image::board::edge::common::run+0x726>
 c22:	f64f 7000 	movw	r0, #65280	; 0xff00
 c26:	4651      	mov	r1, sl
 c28:	f2c0 00ff 	movt	r0, #255	; 0xff
 c2c:	4004      	ands	r4, r0
 c2e:	ea44 6008 	orr.w	r0, r4, r8, lsl #24
 c32:	f50d 7886 	add.w	r8, sp, #268	; 0x10c
 c36:	f040 0029 	orr.w	r0, r0, #41	; 0x29
 c3a:	9039      	str	r0, [sp, #228]	; 0xe4
 c3c:	f8cd 90ec 	str.w	r9, [sp, #236]	; 0xec
 c40:	9839      	ldr	r0, [sp, #228]	; 0xe4
 c42:	9043      	str	r0, [sp, #268]	; 0x10c
 c44:	2004      	movs	r0, #4
 c46:	903a      	str	r0, [sp, #232]	; 0xe8
 c48:	f8cd 80e4 	str.w	r8, [sp, #228]	; 0xe4
 c4c:	f8cd b0fc 	str.w	fp, [sp, #252]	; 0xfc
 c50:	df00      	svc	0
 c52:	f044 002a 	orr.w	r0, r4, #42	; 0x2a
 c56:	9039      	str	r0, [sp, #228]	; 0xe4
 c58:	f8cd 90ec 	str.w	r9, [sp, #236]	; 0xec
 c5c:	4651      	mov	r1, sl
 c5e:	9839      	ldr	r0, [sp, #228]	; 0xe4
 c60:	9043      	str	r0, [sp, #268]	; 0x10c
 c62:	2004      	movs	r0, #4
 c64:	e9cd 8039 	strd	r8, r0, [sp, #228]	; 0xe4
 c68:	f8cd b0fc 	str.w	fp, [sp, #252]	; 0xfc
 c6c:	df00      	svc	0
 c6e:	9b06      	ldr	r3, [sp, #24]
 c70:	a836      	add	r0, sp, #216	; 0xd8
 c72:	9307      	str	r3, [sp, #28]
 c74:	a937      	add	r1, sp, #220	; 0xdc
 c76:	9505      	str	r5, [sp, #20]
 c78:	f8dd 8010 	ldr.w	r8, [sp, #16]
 c7c:	e4fb      	b.n	676 <iot_image::board::edge::common::run+0x12e>
 c7e:	f640 702a 	movw	r0, #3882	; 0xf2a
 c82:	2109      	movs	r1, #9
 c84:	f2c0 0000 	movt	r0, #0
 c88:	f000 f84f 	bl	d2a <core::option::expect_failed>
 c8c:	f000 f844 	bl	d18 <core::option::unwrap_failed>
 c90:	2102      	movs	r1, #2
 c92:	f000 f835 	bl	d00 <core::panicking::panic_bounds_check>
 c96:	2000      	movs	r0, #0
 c98:	f1a7 012e 	sub.w	r1, r7, #46	; 0x2e
 c9c:	9039      	str	r0, [sp, #228]	; 0xe4
 c9e:	a838      	add	r0, sp, #224	; 0xe0
 ca0:	aa39      	add	r2, sp, #228	; 0xe4
 ca2:	f7ff fa1d 	bl	e0 <core::panicking::assert_failed>
 ca6:	f640 70b3 	movw	r0, #4019	; 0xfb3
 caa:	211e      	movs	r1, #30
 cac:	f2c0 0000 	movt	r0, #0
 cb0:	f000 f83b 	bl	d2a <core::option::expect_failed>
 cb4:	f640 7033 	movw	r0, #3891	; 0xf33
 cb8:	211e      	movs	r1, #30
 cba:	f2c0 0000 	movt	r0, #0
 cbe:	f000 f834 	bl	d2a <core::option::expect_failed>
