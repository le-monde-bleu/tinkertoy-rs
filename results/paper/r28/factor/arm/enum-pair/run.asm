 548:	b580      	push	{r7, lr}
 54a:	466f      	mov	r7, sp
 54c:	b0c0      	sub	sp, #256	; 0x100
 54e:	f240 051c 	movw	r5, #28
 552:	2000      	movs	r0, #0
 554:	f827 0cde 	strh.w	r0, [r7, #-222]
 558:	f2c2 0500 	movt	r5, #8192	; 0x2000
 55c:	6828      	ldr	r0, [r5, #0]
 55e:	1c41      	adds	r1, r0, #1
 560:	f080 83a9 	bcs.w	cb6 <iot_image::board::edge::common::run+0x76e>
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
 58a:	a83b      	add	r0, sp, #236	; 0xec
 58c:	a909      	add	r1, sp, #36	; 0x24
 58e:	3003      	adds	r0, #3
 590:	220a      	movs	r2, #10
 592:	f000 fc20 	bl	dd6 <__aeabi_memcpy>
 596:	6828      	ldr	r0, [r5, #0]
 598:	1c41      	adds	r1, r0, #1
 59a:	f080 838c 	bcs.w	cb6 <iot_image::board::edge::common::run+0x76e>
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
 5c4:	f10d 0bd4 	add.w	fp, sp, #212	; 0xd4
 5c8:	ad09      	add	r5, sp, #36	; 0x24
 5ca:	f10b 0003 	add.w	r0, fp, #3
 5ce:	220a      	movs	r2, #10
 5d0:	4629      	mov	r1, r5
 5d2:	f000 fc00 	bl	dd6 <__aeabi_memcpy>
 5d6:	f10d 0aec 	add.w	sl, sp, #236	; 0xec
 5da:	f105 0025 	add.w	r0, r5, #37	; 0x25
 5de:	220d      	movs	r2, #13
 5e0:	4651      	mov	r1, sl
 5e2:	f000 fbf8 	bl	dd6 <__aeabi_memcpy>
 5e6:	f04f 0900 	mov.w	r9, #0
 5ea:	f105 0075 	add.w	r0, r5, #117	; 0x75
 5ee:	e9cd 9623 	strd	r9, r6, [sp, #140]	; 0x8c
 5f2:	2602      	movs	r6, #2
 5f4:	4659      	mov	r1, fp
 5f6:	220d      	movs	r2, #13
 5f8:	e9cd 940f 	strd	r9, r4, [sp, #60]	; 0x3c
 5fc:	f1a7 04de 	sub.w	r4, r7, #222	; 0xde
 600:	f88d 9098 	strb.w	r9, [sp, #152]	; 0x98
 604:	f8cd 9094 	str.w	r9, [sp, #148]	; 0x94
 608:	f8cd 9080 	str.w	r9, [sp, #128]	; 0x80
 60c:	f8cd 9074 	str.w	r9, [sp, #116]	; 0x74
 610:	f8cd 906e 	str.w	r9, [sp, #110]	; 0x6e
 614:	f88d 906c 	strb.w	r9, [sp, #108]	; 0x6c
 618:	f8cd 905c 	str.w	r9, [sp, #92]	; 0x5c
 61c:	f88d 6056 	strb.w	r6, [sp, #86]	; 0x56
 620:	f88d 9048 	strb.w	r9, [sp, #72]	; 0x48
 624:	f8cd 9044 	str.w	r9, [sp, #68]	; 0x44
 628:	f8cd 9030 	str.w	r9, [sp, #48]	; 0x30
 62c:	f8cd 9024 	str.w	r9, [sp, #36]	; 0x24
 630:	9416      	str	r4, [sp, #88]	; 0x58
 632:	f000 fbd0 	bl	dd6 <__aeabi_memcpy>
 636:	1c60      	adds	r0, r4, #1
 638:	902a      	str	r0, [sp, #168]	; 0xa8
 63a:	f105 084a 	add.w	r8, r5, #74	; 0x4a
 63e:	2202      	movs	r2, #2
 640:	a832      	add	r0, sp, #200	; 0xc8
 642:	a933      	add	r1, sp, #204	; 0xcc
 644:	f88d 60a6 	strb.w	r6, [sp, #166]	; 0xa6
 648:	9207      	str	r2, [sp, #28]
 64a:	2200      	movs	r2, #0
 64c:	f8ad 90c4 	strh.w	r9, [sp, #196]	; 0xc4
 650:	f8cd 90be 	str.w	r9, [sp, #190]	; 0xbe
 654:	f88d 90bc 	strb.w	r9, [sp, #188]	; 0xbc
 658:	f8cd 90ac 	str.w	r9, [sp, #172]	; 0xac
 65c:	e9cd 9932 	strd	r9, r9, [sp, #200]	; 0xc8
 660:	f8ad 90d0 	strh.w	r9, [sp, #208]	; 0xd0
 664:	9205      	str	r2, [sp, #20]
 666:	e9cd 2200 	strd	r2, r2, [sp]
 66a:	f8cd 8010 	str.w	r8, [sp, #16]
 66e:	eb00 0046 	add.w	r0, r0, r6, lsl #1
 672:	9003      	str	r0, [sp, #12]
 674:	9801      	ldr	r0, [sp, #4]
 676:	3801      	subs	r0, #1
 678:	f000 0003 	and.w	r0, r0, #3
 67c:	4408      	add	r0, r1
 67e:	9002      	str	r0, [sp, #8]
 680:	9306      	str	r3, [sp, #24]
 682:	f8cd 90dc 	str.w	r9, [sp, #220]	; 0xdc
 686:	4651      	mov	r1, sl
 688:	e9cd 9935 	strd	r9, r9, [sp, #212]	; 0xd4
 68c:	2003      	movs	r0, #3
 68e:	f8cd b0ec 	str.w	fp, [sp, #236]	; 0xec
 692:	df00      	svc	0
 694:	2800      	cmp	r0, #0
 696:	d0f4      	beq.n	682 <iot_image::board::edge::common::run+0x13a>
 698:	4604      	mov	r4, r0
 69a:	f44f 407f 	mov.w	r0, #65280	; 0xff00
 69e:	ea00 2014 	and.w	r0, r0, r4, lsr #8
 6a2:	b2a1      	uxth	r1, r4
 6a4:	ea40 2511 	orr.w	r5, r0, r1, lsr #8
 6a8:	b2e2      	uxtb	r2, r4
 6aa:	ea4f 6c14 	mov.w	ip, r4, lsr #24
 6ae:	2a07      	cmp	r2, #7
 6b0:	f000 80af 	beq.w	812 <iot_image::board::edge::common::run+0x2ca>
 6b4:	2a08      	cmp	r2, #8
 6b6:	f000 807a 	beq.w	7ae <iot_image::board::edge::common::run+0x266>
 6ba:	2a09      	cmp	r2, #9
 6bc:	bf08      	it	eq
 6be:	ebb9 6f14 	cmpeq.w	r9, r4, lsr #24
 6c2:	f040 80e1 	bne.w	888 <iot_image::board::edge::common::run+0x340>
 6c6:	9807      	ldr	r0, [sp, #28]
 6c8:	b2c0      	uxtb	r0, r0
 6ca:	2802      	cmp	r0, #2
 6cc:	bf1c      	itt	ne
 6ce:	9806      	ldrne	r0, [sp, #24]
 6d0:	f010 0001 	andsne.w	r0, r0, #1
 6d4:	f000 80d8 	beq.w	888 <iot_image::board::edge::common::run+0x340>
 6d8:	9805      	ldr	r0, [sp, #20]
 6da:	4285      	cmp	r5, r0
 6dc:	f040 80d4 	bne.w	888 <iot_image::board::edge::common::run+0x340>
 6e0:	aa33      	add	r2, sp, #204	; 0xcc
 6e2:	2600      	movs	r6, #0
 6e4:	2000      	movs	r0, #0
 6e6:	5c11      	ldrb	r1, [r2, r0]
 6e8:	3001      	adds	r0, #1
 6ea:	2804      	cmp	r0, #4
 6ec:	440e      	add	r6, r1
 6ee:	d1fa      	bne.n	6e6 <iot_image::board::edge::common::run+0x19e>
 6f0:	f8bd 10d0 	ldrh.w	r1, [sp, #208]	; 0xd0
 6f4:	b2b0      	uxth	r0, r6
 6f6:	f827 6c2e 	strh.w	r6, [r7, #-46]
 6fa:	4281      	cmp	r1, r0
 6fc:	f040 82c5 	bne.w	c8a <iot_image::board::edge::common::run+0x742>
 700:	f8cd 90dc 	str.w	r9, [sp, #220]	; 0xdc
 704:	4651      	mov	r1, sl
 706:	e9cd 9935 	strd	r9, r9, [sp, #212]	; 0xd4
 70a:	200a      	movs	r0, #10
 70c:	f8cd b0ec 	str.w	fp, [sp, #236]	; 0xec
 710:	df00      	svc	0
 712:	2800      	cmp	r0, #0
 714:	f000 82c1 	beq.w	c9a <iot_image::board::edge::common::run+0x752>
 718:	4605      	mov	r5, r0
 71a:	f64f 7000 	movw	r0, #65280	; 0xff00
 71e:	f2c0 00ff 	movt	r0, #255	; 0xff
 722:	4651      	mov	r1, sl
 724:	4020      	ands	r0, r4
 726:	9006      	str	r0, [sp, #24]
 728:	f040 002d 	orr.w	r0, r0, #45	; 0x2d
 72c:	9035      	str	r0, [sp, #212]	; 0xd4
 72e:	2400      	movs	r4, #0
 730:	f8cd b0ec 	str.w	fp, [sp, #236]	; 0xec
 734:	9835      	ldr	r0, [sp, #212]	; 0xd4
 736:	903f      	str	r0, [sp, #252]	; 0xfc
 738:	2004      	movs	r0, #4
 73a:	9036      	str	r0, [sp, #216]	; 0xd8
 73c:	a83f      	add	r0, sp, #252	; 0xfc
 73e:	9035      	str	r0, [sp, #212]	; 0xd4
 740:	2004      	movs	r0, #4
 742:	9437      	str	r4, [sp, #220]	; 0xdc
 744:	df00      	svc	0
 746:	9535      	str	r5, [sp, #212]	; 0xd4
 748:	ad3f      	add	r5, sp, #252	; 0xfc
 74a:	9437      	str	r4, [sp, #220]	; 0xdc
 74c:	4651      	mov	r1, sl
 74e:	9835      	ldr	r0, [sp, #212]	; 0xd4
 750:	903f      	str	r0, [sp, #252]	; 0xfc
 752:	2004      	movs	r0, #4
 754:	9036      	str	r0, [sp, #216]	; 0xd8
 756:	9535      	str	r5, [sp, #212]	; 0xd4
 758:	f8cd b0ec 	str.w	fp, [sp, #236]	; 0xec
 75c:	df00      	svc	0
 75e:	9437      	str	r4, [sp, #220]	; 0xdc
 760:	e9cd 4435 	strd	r4, r4, [sp, #212]	; 0xd4
 764:	4651      	mov	r1, sl
 766:	f8cd b0ec 	str.w	fp, [sp, #236]	; 0xec
 76a:	2007      	movs	r0, #7
 76c:	df00      	svc	0
 76e:	9035      	str	r0, [sp, #212]	; 0xd4
 770:	9437      	str	r4, [sp, #220]	; 0xdc
 772:	4651      	mov	r1, sl
 774:	9835      	ldr	r0, [sp, #212]	; 0xd4
 776:	903f      	str	r0, [sp, #252]	; 0xfc
 778:	2004      	movs	r0, #4
 77a:	e9cd 5035 	strd	r5, r0, [sp, #212]	; 0xd4
 77e:	f8cd b0ec 	str.w	fp, [sp, #236]	; 0xec
 782:	df00      	svc	0
 784:	f026 0003 	bic.w	r0, r6, #3
 788:	9906      	ldr	r1, [sp, #24]
 78a:	ea41 5080 	orr.w	r0, r1, r0, lsl #22
 78e:	4651      	mov	r1, sl
 790:	f040 002c 	orr.w	r0, r0, #44	; 0x2c
 794:	9035      	str	r0, [sp, #212]	; 0xd4
 796:	9437      	str	r4, [sp, #220]	; 0xdc
 798:	9835      	ldr	r0, [sp, #212]	; 0xd4
 79a:	903f      	str	r0, [sp, #252]	; 0xfc
 79c:	2000      	movs	r0, #0
 79e:	9006      	str	r0, [sp, #24]
 7a0:	2004      	movs	r0, #4
 7a2:	e9cd 5035 	strd	r5, r0, [sp, #212]	; 0xd4
 7a6:	f8cd b0ec 	str.w	fp, [sp, #236]	; 0xec
 7aa:	df00      	svc	0
 7ac:	e769      	b.n	682 <iot_image::board::edge::common::run+0x13a>
 7ae:	9807      	ldr	r0, [sp, #28]
 7b0:	b2c1      	uxtb	r1, r0
 7b2:	2902      	cmp	r1, #2
 7b4:	d068      	beq.n	888 <iot_image::board::edge::common::run+0x340>
 7b6:	9806      	ldr	r0, [sp, #24]
 7b8:	07c0      	lsls	r0, r0, #31
 7ba:	d165      	bne.n	888 <iot_image::board::edge::common::run+0x340>
 7bc:	9805      	ldr	r0, [sp, #20]
 7be:	4285      	cmp	r5, r0
 7c0:	bf08      	it	eq
 7c2:	4561      	cmpeq	r1, ip
 7c4:	d160      	bne.n	888 <iot_image::board::edge::common::run+0x340>
 7c6:	9a03      	ldr	r2, [sp, #12]
 7c8:	7811      	ldrb	r1, [r2, #0]
 7ca:	7850      	ldrb	r0, [r2, #1]
 7cc:	2901      	cmp	r1, #1
 7ce:	f882 9000 	strb.w	r9, [r2]
 7d2:	d104      	bne.n	7de <iot_image::board::edge::common::run+0x296>
 7d4:	9902      	ldr	r1, [sp, #8]
 7d6:	7809      	ldrb	r1, [r1, #0]
 7d8:	4288      	cmp	r0, r1
 7da:	f000 81a3 	beq.w	b24 <iot_image::board::edge::common::run+0x5dc>
 7de:	f64f 7000 	movw	r0, #65280	; 0xff00
 7e2:	21ff      	movs	r1, #255	; 0xff
 7e4:	f2c0 00ff 	movt	r0, #255	; 0xff
 7e8:	f2c0 7100 	movt	r1, #1792	; 0x700
 7ec:	4020      	ands	r0, r4
 7ee:	4408      	add	r0, r1
 7f0:	4651      	mov	r1, sl
 7f2:	f100 7080 	add.w	r0, r0, #16777216	; 0x1000000
 7f6:	9035      	str	r0, [sp, #212]	; 0xd4
 7f8:	f8cd 90dc 	str.w	r9, [sp, #220]	; 0xdc
 7fc:	9835      	ldr	r0, [sp, #212]	; 0xd4
 7fe:	903f      	str	r0, [sp, #252]	; 0xfc
 800:	2004      	movs	r0, #4
 802:	9036      	str	r0, [sp, #216]	; 0xd8
 804:	a83f      	add	r0, sp, #252	; 0xfc
 806:	9035      	str	r0, [sp, #212]	; 0xd4
 808:	2004      	movs	r0, #4
 80a:	f8cd b0ec 	str.w	fp, [sp, #236]	; 0xec
 80e:	df00      	svc	0
 810:	e737      	b.n	682 <iot_image::board::edge::common::run+0x13a>
 812:	9807      	ldr	r0, [sp, #28]
 814:	b2c0      	uxtb	r0, r0
 816:	2802      	cmp	r0, #2
 818:	d136      	bne.n	888 <iot_image::board::edge::common::run+0x340>
 81a:	ab32      	add	r3, sp, #200	; 0xc8
 81c:	21a0      	movs	r1, #160	; 0xa0
 81e:	4640      	mov	r0, r8
 820:	b1c1      	cbz	r1, 854 <iot_image::board::edge::common::run+0x30c>
 822:	f830 2b50 	ldrh.w	r2, [r0], #80
 826:	3950      	subs	r1, #80	; 0x50
 828:	42aa      	cmp	r2, r5
 82a:	d1f9      	bne.n	820 <iot_image::board::edge::common::run+0x2d8>
 82c:	f810 1c52 	ldrb.w	r1, [r0, #-82]
 830:	2901      	cmp	r1, #1
 832:	d10f      	bne.n	854 <iot_image::board::edge::common::run+0x30c>
 834:	f810 8c51 	ldrb.w	r8, [r0, #-81]
 838:	f1b8 0f7d 	cmp.w	r8, #125	; 0x7d
 83c:	d80a      	bhi.n	854 <iot_image::board::edge::common::run+0x30c>
 83e:	2600      	movs	r6, #0
 840:	2104      	movs	r1, #4
 842:	f813 2016 	ldrb.w	r2, [r3, r6, lsl #1]
 846:	2a01      	cmp	r2, #1
 848:	f040 8190 	bne.w	b6c <iot_image::board::edge::common::run+0x624>
 84c:	3902      	subs	r1, #2
 84e:	f106 0601 	add.w	r6, r6, #1
 852:	d1f6      	bne.n	842 <iot_image::board::edge::common::run+0x2fa>
 854:	f64f 7000 	movw	r0, #65280	; 0xff00
 858:	21ff      	movs	r1, #255	; 0xff
 85a:	f2c0 00ff 	movt	r0, #255	; 0xff
 85e:	f2c0 7100 	movt	r1, #1792	; 0x700
 862:	4020      	ands	r0, r4
 864:	4308      	orrs	r0, r1
 866:	9035      	str	r0, [sp, #212]	; 0xd4
 868:	f8cd 90dc 	str.w	r9, [sp, #220]	; 0xdc
 86c:	4651      	mov	r1, sl
 86e:	9835      	ldr	r0, [sp, #212]	; 0xd4
 870:	903f      	str	r0, [sp, #252]	; 0xfc
 872:	2004      	movs	r0, #4
 874:	9036      	str	r0, [sp, #216]	; 0xd8
 876:	a83f      	add	r0, sp, #252	; 0xfc
 878:	9035      	str	r0, [sp, #212]	; 0xd4
 87a:	2004      	movs	r0, #4
 87c:	f8cd b0ec 	str.w	fp, [sp, #236]	; 0xec
 880:	df00      	svc	0
 882:	f8dd 8010 	ldr.w	r8, [sp, #16]
 886:	e6fc      	b.n	682 <iot_image::board::edge::common::run+0x13a>
 888:	2d00      	cmp	r5, #0
 88a:	f000 8101 	beq.w	a90 <iot_image::board::edge::common::run+0x548>
 88e:	2a01      	cmp	r2, #1
 890:	d142      	bne.n	918 <iot_image::board::edge::common::run+0x3d0>
 892:	f8bd 10c4 	ldrh.w	r1, [sp, #196]	; 0xc4
 896:	f64f 70ff 	movw	r0, #65535	; 0xffff
 89a:	22ff      	movs	r2, #255	; 0xff
 89c:	4281      	cmp	r1, r0
 89e:	f000 80f8 	beq.w	a92 <iot_image::board::edge::common::run+0x54a>
 8a2:	3101      	adds	r1, #1
 8a4:	42a9      	cmp	r1, r5
 8a6:	bf08      	it	eq
 8a8:	ebb9 6f54 	cmpeq.w	r9, r4, lsr #25
 8ac:	f040 80f1 	bne.w	a92 <iot_image::board::edge::common::run+0x54a>
 8b0:	eb0c 008c 	add.w	r0, ip, ip, lsl #2
 8b4:	a909      	add	r1, sp, #36	; 0x24
 8b6:	eb01 1000 	add.w	r0, r1, r0, lsl #4
 8ba:	f8b0 104a 	ldrh.w	r1, [r0, #74]	; 0x4a
 8be:	2900      	cmp	r1, #0
 8c0:	f040 80e7 	bne.w	a92 <iot_image::board::edge::common::run+0x54a>
 8c4:	f890 1032 	ldrb.w	r1, [r0, #50]	; 0x32
 8c8:	2902      	cmp	r1, #2
 8ca:	bf04      	itt	eq
 8cc:	f890 1024 	ldrbeq.w	r1, [r0, #36]	; 0x24
 8d0:	2900      	cmpeq	r1, #0
 8d2:	f040 80de 	bne.w	a92 <iot_image::board::edge::common::run+0x54a>
 8d6:	6a01      	ldr	r1, [r0, #32]
 8d8:	3101      	adds	r1, #1
 8da:	f000 80da 	beq.w	a92 <iot_image::board::edge::common::run+0x54a>
 8de:	6b43      	ldr	r3, [r0, #52]	; 0x34
 8e0:	2601      	movs	r6, #1
 8e2:	69c2      	ldr	r2, [r0, #28]
 8e4:	2b00      	cmp	r3, #0
 8e6:	f880 6024 	strb.w	r6, [r0, #36]	; 0x24
 8ea:	6201      	str	r1, [r0, #32]
 8ec:	f8c0 9034 	str.w	r9, [r0, #52]	; 0x34
 8f0:	f000 81da 	beq.w	ca8 <iot_image::board::edge::common::run+0x760>
 8f4:	f883 9000 	strb.w	r9, [r3]
 8f8:	f8a0 904c 	strh.w	r9, [r0, #76]	; 0x4c
 8fc:	f8a0 504a 	strh.w	r5, [r0, #74]	; 0x4a
 900:	e9c0 630e 	strd	r6, r3, [r0, #56]	; 0x38
 904:	e9c0 2110 	strd	r2, r1, [r0, #64]	; 0x40
 908:	f880 9032 	strb.w	r9, [r0, #50]	; 0x32
 90c:	8606      	strh	r6, [r0, #48]	; 0x30
 90e:	e9c0 210a 	strd	r2, r1, [r0, #40]	; 0x28
 912:	f8ad 50c4 	strh.w	r5, [sp, #196]	; 0xc4
 916:	e0fb      	b.n	b10 <iot_image::board::edge::common::run+0x5c8>
 918:	23a0      	movs	r3, #160	; 0xa0
 91a:	4641      	mov	r1, r8
 91c:	2b00      	cmp	r3, #0
 91e:	f000 80b7 	beq.w	a90 <iot_image::board::edge::common::run+0x548>
 922:	460e      	mov	r6, r1
 924:	f101 0050 	add.w	r0, r1, #80	; 0x50
 928:	f836 194a 	ldrh.w	r1, [r6], #-74
 92c:	3b50      	subs	r3, #80	; 0x50
 92e:	42a9      	cmp	r1, r5
 930:	4601      	mov	r1, r0
 932:	d1f3      	bne.n	91c <iot_image::board::edge::common::run+0x3d4>
 934:	1e91      	subs	r1, r2, #2
 936:	2904      	cmp	r1, #4
 938:	f200 80aa 	bhi.w	a90 <iot_image::board::edge::common::run+0x548>
 93c:	e8df f001 	tbb	[pc, r1]
 940:	442c6f03 	.word	0x442c6f03
 944:	0017      	.short	0x0017
 946:	0e60      	lsrs	r0, r4, #25
 948:	22ff      	movs	r2, #255	; 0xff
 94a:	283e      	cmp	r0, #62	; 0x3e
 94c:	f200 80a1 	bhi.w	a92 <iot_image::board::edge::common::run+0x54a>
 950:	f896 004c 	ldrb.w	r0, [r6, #76]	; 0x4c
 954:	07c0      	lsls	r0, r0, #31
 956:	bf04      	itt	eq
 958:	6bb0      	ldreq	r0, [r6, #56]	; 0x38
 95a:	2801      	cmpeq	r0, #1
 95c:	f040 8099 	bne.w	a92 <iot_image::board::edge::common::run+0x54a>
 960:	6bf0      	ldr	r0, [r6, #60]	; 0x3c
 962:	f880 c000 	strb.w	ip, [r0]
 966:	2001      	movs	r0, #1
 968:	f886 004c 	strb.w	r0, [r6, #76]	; 0x4c
 96c:	e068      	b.n	a40 <iot_image::board::edge::common::run+0x4f8>
 96e:	f896 0032 	ldrb.w	r0, [r6, #50]	; 0x32
 972:	2802      	cmp	r0, #2
 974:	f000 808c 	beq.w	a90 <iot_image::board::edge::common::run+0x548>
 978:	f896 0030 	ldrb.w	r0, [r6, #48]	; 0x30
 97c:	f886 9030 	strb.w	r9, [r6, #48]	; 0x30
 980:	2801      	cmp	r0, #1
 982:	f040 8085 	bne.w	a90 <iot_image::board::edge::common::run+0x548>
 986:	6b70      	ldr	r0, [r6, #52]	; 0x34
 988:	2800      	cmp	r0, #0
 98a:	d059      	beq.n	a40 <iot_image::board::edge::common::run+0x4f8>
 98c:	2002      	movs	r0, #2
 98e:	f886 9024 	strb.w	r9, [r6, #36]	; 0x24
 992:	f886 0032 	strb.w	r0, [r6, #50]	; 0x32
 996:	e053      	b.n	a40 <iot_image::board::edge::common::run+0x4f8>
 998:	6bb0      	ldr	r0, [r6, #56]	; 0x38
 99a:	2802      	cmp	r0, #2
 99c:	d178      	bne.n	a90 <iot_image::board::edge::common::run+0x548>
 99e:	f896 1032 	ldrb.w	r1, [r6, #50]	; 0x32
 9a2:	6bf0      	ldr	r0, [r6, #60]	; 0x3c
 9a4:	2902      	cmp	r1, #2
 9a6:	f8c6 9038 	str.w	r9, [r6, #56]	; 0x38
 9aa:	d00b      	beq.n	9c4 <iot_image::board::edge::common::run+0x47c>
 9ac:	6c31      	ldr	r1, [r6, #64]	; 0x40
 9ae:	6ab2      	ldr	r2, [r6, #40]	; 0x28
 9b0:	428a      	cmp	r2, r1
 9b2:	d107      	bne.n	9c4 <iot_image::board::edge::common::run+0x47c>
 9b4:	6c71      	ldr	r1, [r6, #68]	; 0x44
 9b6:	6af2      	ldr	r2, [r6, #44]	; 0x2c
 9b8:	428a      	cmp	r2, r1
 9ba:	bf04      	itt	eq
 9bc:	6b71      	ldreq	r1, [r6, #52]	; 0x34
 9be:	2900      	cmpeq	r1, #0
 9c0:	f000 80a9 	beq.w	b16 <iot_image::board::edge::common::run+0x5ce>
 9c4:	b3e0      	cbz	r0, a40 <iot_image::board::edge::common::run+0x4f8>
 9c6:	e159      	b.n	c7c <iot_image::board::edge::common::run+0x734>
 9c8:	f896 004c 	ldrb.w	r0, [r6, #76]	; 0x4c
 9cc:	2800      	cmp	r0, #0
 9ce:	d05f      	beq.n	a90 <iot_image::board::edge::common::run+0x548>
 9d0:	f896 004d 	ldrb.w	r0, [r6, #77]	; 0x4d
 9d4:	2800      	cmp	r0, #0
 9d6:	d15b      	bne.n	a90 <iot_image::board::edge::common::run+0x548>
 9d8:	f896 0032 	ldrb.w	r0, [r6, #50]	; 0x32
 9dc:	2802      	cmp	r0, #2
 9de:	d057      	beq.n	a90 <iot_image::board::edge::common::run+0x548>
 9e0:	69b0      	ldr	r0, [r6, #24]
 9e2:	2801      	cmp	r0, #1
 9e4:	f200 8147 	bhi.w	c76 <iot_image::board::edge::common::run+0x72e>
 9e8:	eb00 0140 	add.w	r1, r0, r0, lsl #1
 9ec:	f856 1021 	ldr.w	r1, [r6, r1, lsl #2]
 9f0:	2900      	cmp	r1, #0
 9f2:	bf18      	it	ne
 9f4:	f1c0 0001 	rsbne	r0, r0, #1
 9f8:	eb00 0040 	add.w	r0, r0, r0, lsl #1
 9fc:	f856 1020 	ldr.w	r1, [r6, r0, lsl #2]
 a00:	2900      	cmp	r1, #0
 a02:	d145      	bne.n	a90 <iot_image::board::edge::common::run+0x548>
 a04:	e9d6 120a 	ldrd	r1, r2, [r6, #40]	; 0x28
 a08:	eb06 0080 	add.w	r0, r6, r0, lsl #2
 a0c:	2301      	movs	r3, #1
 a0e:	6082      	str	r2, [r0, #8]
 a10:	e9c0 3100 	strd	r3, r1, [r0]
 a14:	f886 304d 	strb.w	r3, [r6, #77]	; 0x4d
 a18:	f886 3031 	strb.w	r3, [r6, #49]	; 0x31
 a1c:	e010      	b.n	a40 <iot_image::board::edge::common::run+0x4f8>
 a1e:	f896 004c 	ldrb.w	r0, [r6, #76]	; 0x4c
 a22:	b940      	cbnz	r0, a36 <iot_image::board::edge::common::run+0x4ee>
 a24:	f896 0032 	ldrb.w	r0, [r6, #50]	; 0x32
 a28:	22ff      	movs	r2, #255	; 0xff
 a2a:	2802      	cmp	r0, #2
 a2c:	d031      	beq.n	a92 <iot_image::board::edge::common::run+0x54a>
 a2e:	f896 0030 	ldrb.w	r0, [r6, #48]	; 0x30
 a32:	07c0      	lsls	r0, r0, #31
 a34:	d12d      	bne.n	a92 <iot_image::board::edge::common::run+0x54a>
 a36:	6bb0      	ldr	r0, [r6, #56]	; 0x38
 a38:	2801      	cmp	r0, #1
 a3a:	d129      	bne.n	a90 <iot_image::board::edge::common::run+0x548>
 a3c:	2002      	movs	r0, #2
 a3e:	63b0      	str	r0, [r6, #56]	; 0x38
 a40:	69b0      	ldr	r0, [r6, #24]
 a42:	2801      	cmp	r0, #1
 a44:	f200 8117 	bhi.w	c76 <iot_image::board::edge::common::run+0x72e>
 a48:	eb00 0040 	add.w	r0, r0, r0, lsl #1
 a4c:	f856 1020 	ldr.w	r1, [r6, r0, lsl #2]
 a50:	f846 9020 	str.w	r9, [r6, r0, lsl #2]
 a54:	07c9      	lsls	r1, r1, #31
 a56:	d034      	beq.n	ac2 <iot_image::board::edge::common::run+0x57a>
 a58:	eb06 0080 	add.w	r0, r6, r0, lsl #2
 a5c:	e9d0 1301 	ldrd	r1, r3, [r0, #4]
 a60:	4630      	mov	r0, r6
 a62:	f810 2f32 	ldrb.w	r2, [r0, #50]!
 a66:	f850 5c1a 	ldr.w	r5, [r0, #-26]
 a6a:	2a02      	cmp	r2, #2
 a6c:	f1c5 0501 	rsb	r5, r5, #1
 a70:	f840 5c1a 	str.w	r5, [r0, #-26]
 a74:	d047      	beq.n	b06 <iot_image::board::edge::common::run+0x5be>
 a76:	6ab5      	ldr	r5, [r6, #40]	; 0x28
 a78:	42a9      	cmp	r1, r5
 a7a:	bf04      	itt	eq
 a7c:	6af1      	ldreq	r1, [r6, #44]	; 0x2c
 a7e:	428b      	cmpeq	r3, r1
 a80:	d124      	bne.n	acc <iot_image::board::edge::common::run+0x584>
 a82:	2101      	movs	r1, #1
 a84:	f886 1032 	strb.w	r1, [r6, #50]	; 0x32
 a88:	f896 1030 	ldrb.w	r1, [r6, #48]	; 0x30
 a8c:	bb19      	cbnz	r1, ad6 <iot_image::board::edge::common::run+0x58e>
 a8e:	e02f      	b.n	af0 <iot_image::board::edge::common::run+0x5a8>
 a90:	22ff      	movs	r2, #255	; 0xff
 a92:	f64f 7000 	movw	r0, #65280	; 0xff00
 a96:	b2d1      	uxtb	r1, r2
 a98:	f2c0 00ff 	movt	r0, #255	; 0xff
 a9c:	4020      	ands	r0, r4
 a9e:	ea40 6004 	orr.w	r0, r0, r4, lsl #24
 aa2:	4308      	orrs	r0, r1
 aa4:	9035      	str	r0, [sp, #212]	; 0xd4
 aa6:	f8cd 90dc 	str.w	r9, [sp, #220]	; 0xdc
 aaa:	4651      	mov	r1, sl
 aac:	9835      	ldr	r0, [sp, #212]	; 0xd4
 aae:	903f      	str	r0, [sp, #252]	; 0xfc
 ab0:	2004      	movs	r0, #4
 ab2:	9036      	str	r0, [sp, #216]	; 0xd8
 ab4:	a83f      	add	r0, sp, #252	; 0xfc
 ab6:	9035      	str	r0, [sp, #212]	; 0xd4
 ab8:	2004      	movs	r0, #4
 aba:	f8cd b0ec 	str.w	fp, [sp, #236]	; 0xec
 abe:	df00      	svc	0
 ac0:	e5df      	b.n	682 <iot_image::board::edge::common::run+0x13a>
 ac2:	4630      	mov	r0, r6
 ac4:	f810 2f32 	ldrb.w	r2, [r0, #50]!
 ac8:	2a02      	cmp	r2, #2
 aca:	d01c      	beq.n	b06 <iot_image::board::edge::common::run+0x5be>
 acc:	f896 1030 	ldrb.w	r1, [r6, #48]	; 0x30
 ad0:	b171      	cbz	r1, af0 <iot_image::board::edge::common::run+0x5a8>
 ad2:	07d0      	lsls	r0, r2, #31
 ad4:	d01c      	beq.n	b10 <iot_image::board::edge::common::run+0x5c8>
 ad6:	6b70      	ldr	r0, [r6, #52]	; 0x34
 ad8:	b1d0      	cbz	r0, b10 <iot_image::board::edge::common::run+0x5c8>
 ada:	2102      	movs	r1, #2
 adc:	f886 9024 	strb.w	r9, [r6, #36]	; 0x24
 ae0:	f886 1032 	strb.w	r1, [r6, #50]	; 0x32
 ae4:	2101      	movs	r1, #1
 ae6:	7800      	ldrb	r0, [r0, #0]
 ae8:	f886 1048 	strb.w	r1, [r6, #72]	; 0x48
 aec:	2149      	movs	r1, #73	; 0x49
 aee:	e005      	b.n	afc <iot_image::board::edge::common::run+0x5b4>
 af0:	6b71      	ldr	r1, [r6, #52]	; 0x34
 af2:	b169      	cbz	r1, b10 <iot_image::board::edge::common::run+0x5c8>
 af4:	2102      	movs	r1, #2
 af6:	7001      	strb	r1, [r0, #0]
 af8:	2000      	movs	r0, #0
 afa:	2124      	movs	r1, #36	; 0x24
 afc:	5470      	strb	r0, [r6, r1]
 afe:	f896 0032 	ldrb.w	r0, [r6, #50]	; 0x32
 b02:	2802      	cmp	r0, #2
 b04:	d104      	bne.n	b10 <iot_image::board::edge::common::run+0x5c8>
 b06:	f896 0048 	ldrb.w	r0, [r6, #72]	; 0x48
 b0a:	b908      	cbnz	r0, b10 <iot_image::board::edge::common::run+0x5c8>
 b0c:	f8a6 904a 	strh.w	r9, [r6, #74]	; 0x4a
 b10:	f044 0280 	orr.w	r2, r4, #128	; 0x80
 b14:	e7bd      	b.n	a92 <iot_image::board::edge::common::run+0x54a>
 b16:	6370      	str	r0, [r6, #52]	; 0x34
 b18:	f896 0030 	ldrb.w	r0, [r6, #48]	; 0x30
 b1c:	2800      	cmp	r0, #0
 b1e:	f43f af35 	beq.w	98c <iot_image::board::edge::common::run+0x444>
 b22:	e78d      	b.n	a40 <iot_image::board::edge::common::run+0x4f8>
 b24:	9800      	ldr	r0, [sp, #0]
 b26:	f64f 7100 	movw	r1, #65280	; 0xff00
 b2a:	9d07      	ldr	r5, [sp, #28]
 b2c:	f2c0 01ff 	movt	r1, #255	; 0xff
 b30:	4021      	ands	r1, r4
 b32:	4068      	eors	r0, r5
 b34:	07c0      	lsls	r0, r0, #31
 b36:	4628      	mov	r0, r5
 b38:	bf18      	it	ne
 b3a:	f040 0002 	orrne.w	r0, r0, #2
 b3e:	ea41 6000 	orr.w	r0, r1, r0, lsl #24
 b42:	4651      	mov	r1, sl
 b44:	f040 002e 	orr.w	r0, r0, #46	; 0x2e
 b48:	9035      	str	r0, [sp, #212]	; 0xd4
 b4a:	f8cd 90dc 	str.w	r9, [sp, #220]	; 0xdc
 b4e:	9835      	ldr	r0, [sp, #212]	; 0xd4
 b50:	903f      	str	r0, [sp, #252]	; 0xfc
 b52:	2004      	movs	r0, #4
 b54:	9036      	str	r0, [sp, #216]	; 0xd8
 b56:	a83f      	add	r0, sp, #252	; 0xfc
 b58:	9035      	str	r0, [sp, #212]	; 0xd4
 b5a:	2004      	movs	r0, #4
 b5c:	f8cd b0ec 	str.w	fp, [sp, #236]	; 0xec
 b60:	df00      	svc	0
 b62:	9500      	str	r5, [sp, #0]
 b64:	2002      	movs	r0, #2
 b66:	9b06      	ldr	r3, [sp, #24]
 b68:	9007      	str	r0, [sp, #28]
 b6a:	e589      	b.n	680 <iot_image::board::edge::common::run+0x138>
 b6c:	2101      	movs	r1, #1
 b6e:	aa33      	add	r2, sp, #204	; 0xcc
 b70:	f803 1016 	strb.w	r1, [r3, r6, lsl #1]
 b74:	f1b8 0f4f 	cmp.w	r8, #79	; 0x4f
 b78:	9901      	ldr	r1, [sp, #4]
 b7a:	f820 9c50 	strh.w	r9, [r0, #-80]
 b7e:	f800 9c52 	strb.w	r9, [r0, #-82]
 b82:	eb03 0046 	add.w	r0, r3, r6, lsl #1
 b86:	f812 c001 	ldrb.w	ip, [r2, r1]
 b8a:	f880 8001 	strb.w	r8, [r0, #1]
 b8e:	f8bd 00d0 	ldrh.w	r0, [sp, #208]	; 0xd0
 b92:	f802 8001 	strb.w	r8, [r2, r1]
 b96:	eba0 000c 	sub.w	r0, r0, ip
 b9a:	4440      	add	r0, r8
 b9c:	f8ad 00d0 	strh.w	r0, [sp, #208]	; 0xd0
 ba0:	f04f 0000 	mov.w	r0, #0
 ba4:	bf88      	it	hi
 ba6:	2001      	movhi	r0, #1
 ba8:	9006      	str	r0, [sp, #24]
 baa:	1c48      	adds	r0, r1, #1
 bac:	f1b8 0f4f 	cmp.w	r8, #79	; 0x4f
 bb0:	f000 0003 	and.w	r0, r0, #3
 bb4:	9001      	str	r0, [sp, #4]
 bb6:	d930      	bls.n	c1a <iot_image::board::edge::common::run+0x6d2>
 bb8:	f64f 7000 	movw	r0, #65280	; 0xff00
 bbc:	e9cd 9936 	strd	r9, r9, [sp, #216]	; 0xd8
 bc0:	f2c0 00ff 	movt	r0, #255	; 0xff
 bc4:	4004      	ands	r4, r0
 bc6:	f044 0009 	orr.w	r0, r4, #9
 bca:	9035      	str	r0, [sp, #212]	; 0xd4
 bcc:	f8cd b0ec 	str.w	fp, [sp, #236]	; 0xec
 bd0:	4651      	mov	r1, sl
 bd2:	2001      	movs	r0, #1
 bd4:	df00      	svc	0
 bd6:	9007      	str	r0, [sp, #28]
 bd8:	ea44 6008 	orr.w	r0, r4, r8, lsl #24
 bdc:	f04f 0804 	mov.w	r8, #4
 be0:	f040 0029 	orr.w	r0, r0, #41	; 0x29
 be4:	9035      	str	r0, [sp, #212]	; 0xd4
 be6:	f8cd 90dc 	str.w	r9, [sp, #220]	; 0xdc
 bea:	ac3f      	add	r4, sp, #252	; 0xfc
 bec:	9835      	ldr	r0, [sp, #212]	; 0xd4
 bee:	4651      	mov	r1, sl
 bf0:	903f      	str	r0, [sp, #252]	; 0xfc
 bf2:	2004      	movs	r0, #4
 bf4:	f8cd 80d8 	str.w	r8, [sp, #216]	; 0xd8
 bf8:	9435      	str	r4, [sp, #212]	; 0xd4
 bfa:	f8cd b0ec 	str.w	fp, [sp, #236]	; 0xec
 bfe:	df00      	svc	0
 c00:	9807      	ldr	r0, [sp, #28]
 c02:	4651      	mov	r1, sl
 c04:	9035      	str	r0, [sp, #212]	; 0xd4
 c06:	f8cd b0ec 	str.w	fp, [sp, #236]	; 0xec
 c0a:	9835      	ldr	r0, [sp, #212]	; 0xd4
 c0c:	903f      	str	r0, [sp, #252]	; 0xfc
 c0e:	a835      	add	r0, sp, #212	; 0xd4
 c10:	e880 0310 	stmia.w	r0, {r4, r8, r9}
 c14:	2004      	movs	r0, #4
 c16:	df00      	svc	0
 c18:	e025      	b.n	c66 <iot_image::board::edge::common::run+0x71e>
 c1a:	f64f 7000 	movw	r0, #65280	; 0xff00
 c1e:	4651      	mov	r1, sl
 c20:	f2c0 00ff 	movt	r0, #255	; 0xff
 c24:	4004      	ands	r4, r0
 c26:	ea44 6008 	orr.w	r0, r4, r8, lsl #24
 c2a:	f10d 08fc 	add.w	r8, sp, #252	; 0xfc
 c2e:	f040 0029 	orr.w	r0, r0, #41	; 0x29
 c32:	9035      	str	r0, [sp, #212]	; 0xd4
 c34:	f8cd 90dc 	str.w	r9, [sp, #220]	; 0xdc
 c38:	9835      	ldr	r0, [sp, #212]	; 0xd4
 c3a:	903f      	str	r0, [sp, #252]	; 0xfc
 c3c:	2004      	movs	r0, #4
 c3e:	9036      	str	r0, [sp, #216]	; 0xd8
 c40:	f8cd 80d4 	str.w	r8, [sp, #212]	; 0xd4
 c44:	f8cd b0ec 	str.w	fp, [sp, #236]	; 0xec
 c48:	df00      	svc	0
 c4a:	f044 002a 	orr.w	r0, r4, #42	; 0x2a
 c4e:	9035      	str	r0, [sp, #212]	; 0xd4
 c50:	f8cd 90dc 	str.w	r9, [sp, #220]	; 0xdc
 c54:	4651      	mov	r1, sl
 c56:	9835      	ldr	r0, [sp, #212]	; 0xd4
 c58:	903f      	str	r0, [sp, #252]	; 0xfc
 c5a:	2004      	movs	r0, #4
 c5c:	e9cd 8035 	strd	r8, r0, [sp, #212]	; 0xd4
 c60:	f8cd b0ec 	str.w	fp, [sp, #236]	; 0xec
 c64:	df00      	svc	0
 c66:	9b06      	ldr	r3, [sp, #24]
 c68:	a832      	add	r0, sp, #200	; 0xc8
 c6a:	9307      	str	r3, [sp, #28]
 c6c:	a933      	add	r1, sp, #204	; 0xcc
 c6e:	9505      	str	r5, [sp, #20]
 c70:	f8dd 8010 	ldr.w	r8, [sp, #16]
 c74:	e4fb      	b.n	66e <iot_image::board::edge::common::run+0x126>
 c76:	2102      	movs	r1, #2
 c78:	f000 f83e 	bl	cf8 <core::panicking::panic_bounds_check>
 c7c:	f640 704a 	movw	r0, #3914	; 0xf4a
 c80:	2109      	movs	r1, #9
 c82:	f2c0 0000 	movt	r0, #0
 c86:	f000 f84c 	bl	d22 <core::option::expect_failed>
 c8a:	2000      	movs	r0, #0
 c8c:	f1a7 012e 	sub.w	r1, r7, #46	; 0x2e
 c90:	9035      	str	r0, [sp, #212]	; 0xd4
 c92:	a834      	add	r0, sp, #208	; 0xd0
 c94:	aa35      	add	r2, sp, #212	; 0xd4
 c96:	f7ff fa23 	bl	e0 <core::panicking::assert_failed>
 c9a:	f640 70ab 	movw	r0, #4011	; 0xfab
 c9e:	211e      	movs	r1, #30
 ca0:	f2c0 0000 	movt	r0, #0
 ca4:	f000 f83d 	bl	d22 <core::option::expect_failed>
 ca8:	f640 7053 	movw	r0, #3923	; 0xf53
 cac:	211e      	movs	r1, #30
 cae:	f2c0 0000 	movt	r0, #0
 cb2:	f000 f836 	bl	d22 <core::option::expect_failed>
 cb6:	f000 f82b 	bl	d10 <core::option::unwrap_failed>
