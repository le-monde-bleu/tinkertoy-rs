 548:	b580      	push	{r7, lr}
 54a:	466f      	mov	r7, sp
 54c:	b0c0      	sub	sp, #256	; 0x100
 54e:	f240 011c 	movw	r1, #28
 552:	2000      	movs	r0, #0
 554:	f827 0cd2 	strh.w	r0, [r7, #-210]
 558:	f2c2 0100 	movt	r1, #8192	; 0x2000
 55c:	680a      	ldr	r2, [r1, #0]
 55e:	1c53      	adds	r3, r2, #1
 560:	f080 8377 	bcs.w	c52 <iot_image::board::edge::common::run+0x70a>
 564:	e851 0f00 	ldrex	r0, [r1]
 568:	4290      	cmp	r0, r2
 56a:	d108      	bne.n	57e <iot_image::board::edge::common::run+0x36>
 56c:	e841 3200 	strex	r2, r3, [r1]
 570:	2a00      	cmp	r2, #0
 572:	f04f 0200 	mov.w	r2, #0
 576:	bf08      	it	eq
 578:	f04f 32ff 	moveq.w	r2, #4294967295
 57c:	e002      	b.n	584 <iot_image::board::edge::common::run+0x3c>
 57e:	2200      	movs	r2, #0
 580:	f3bf 8f2f 	clrex
 584:	07d2      	lsls	r2, r2, #31
 586:	4602      	mov	r2, r0
 588:	d0e9      	beq.n	55e <iot_image::board::edge::common::run+0x16>
 58a:	680b      	ldr	r3, [r1, #0]
 58c:	1c5e      	adds	r6, r3, #1
 58e:	f080 8360 	bcs.w	c52 <iot_image::board::edge::common::run+0x70a>
 592:	e851 2f00 	ldrex	r2, [r1]
 596:	429a      	cmp	r2, r3
 598:	d108      	bne.n	5ac <iot_image::board::edge::common::run+0x64>
 59a:	e841 6300 	strex	r3, r6, [r1]
 59e:	2b00      	cmp	r3, #0
 5a0:	f04f 0300 	mov.w	r3, #0
 5a4:	bf08      	it	eq
 5a6:	f04f 33ff 	moveq.w	r3, #4294967295
 5aa:	e002      	b.n	5b2 <iot_image::board::edge::common::run+0x6a>
 5ac:	2300      	movs	r3, #0
 5ae:	f3bf 8f2f 	clrex
 5b2:	07db      	lsls	r3, r3, #31
 5b4:	4613      	mov	r3, r2
 5b6:	d0e9      	beq.n	58c <iot_image::board::edge::common::run+0x44>
 5b8:	f04f 0800 	mov.w	r8, #0
 5bc:	2102      	movs	r1, #2
 5be:	e9cd 081b 	strd	r0, r8, [sp, #108]	; 0x6c
 5c2:	f1a7 00d2 	sub.w	r0, r7, #210	; 0xd2
 5c6:	9012      	str	r0, [sp, #72]	; 0x48
 5c8:	3001      	adds	r0, #1
 5ca:	e9cd 282f 	strd	r2, r8, [sp, #188]	; 0xbc
 5ce:	2200      	movs	r2, #0
 5d0:	9026      	str	r0, [sp, #152]	; 0x98
 5d2:	a80c      	add	r0, sp, #48	; 0x30
 5d4:	f100 0948 	add.w	r9, r0, #72	; 0x48
 5d8:	9205      	str	r2, [sp, #20]
 5da:	2202      	movs	r2, #2
 5dc:	f88d 10ba 	strb.w	r1, [sp, #186]	; 0xba
 5e0:	f88d 106a 	strb.w	r1, [sp, #106]	; 0x6a
 5e4:	a835      	add	r0, sp, #212	; 0xd4
 5e6:	f10d 0ae0 	add.w	sl, sp, #224	; 0xe0
 5ea:	f10d 0bfc 	add.w	fp, sp, #252	; 0xfc
 5ee:	a936      	add	r1, sp, #216	; 0xd8
 5f0:	920a      	str	r2, [sp, #40]	; 0x28
 5f2:	2200      	movs	r2, #0
 5f4:	f8ad 80d0 	strh.w	r8, [sp, #208]	; 0xd0
 5f8:	f8ad 80cc 	strh.w	r8, [sp, #204]	; 0xcc
 5fc:	f88d 80ca 	strb.w	r8, [sp, #202]	; 0xca
 600:	f8ad 80c8 	strh.w	r8, [sp, #200]	; 0xc8
 604:	f88d 80c4 	strb.w	r8, [sp, #196]	; 0xc4
 608:	f8cd 80ac 	str.w	r8, [sp, #172]	; 0xac
 60c:	f8cd 80a4 	str.w	r8, [sp, #164]	; 0xa4
 610:	f8cd 809c 	str.w	r8, [sp, #156]	; 0x9c
 614:	f8cd 808c 	str.w	r8, [sp, #140]	; 0x8c
 618:	f8cd 8080 	str.w	r8, [sp, #128]	; 0x80
 61c:	f8ad 807c 	strh.w	r8, [sp, #124]	; 0x7c
 620:	f88d 807a 	strb.w	r8, [sp, #122]	; 0x7a
 624:	f8ad 8078 	strh.w	r8, [sp, #120]	; 0x78
 628:	f88d 8074 	strb.w	r8, [sp, #116]	; 0x74
 62c:	f8cd 805c 	str.w	r8, [sp, #92]	; 0x5c
 630:	f8cd 8054 	str.w	r8, [sp, #84]	; 0x54
 634:	f8cd 804c 	str.w	r8, [sp, #76]	; 0x4c
 638:	f8cd 803c 	str.w	r8, [sp, #60]	; 0x3c
 63c:	f8cd 8030 	str.w	r8, [sp, #48]	; 0x30
 640:	e9cd 8835 	strd	r8, r8, [sp, #212]	; 0xd4
 644:	f8ad 80dc 	strh.w	r8, [sp, #220]	; 0xdc
 648:	9208      	str	r2, [sp, #32]
 64a:	9203      	str	r2, [sp, #12]
 64c:	9201      	str	r2, [sp, #4]
 64e:	f8cd 901c 	str.w	r9, [sp, #28]
 652:	eb00 0046 	add.w	r0, r0, r6, lsl #1
 656:	9006      	str	r0, [sp, #24]
 658:	9805      	ldr	r0, [sp, #20]
 65a:	f020 0003 	bic.w	r0, r0, #3
 65e:	0580      	lsls	r0, r0, #22
 660:	9002      	str	r0, [sp, #8]
 662:	9803      	ldr	r0, [sp, #12]
 664:	3801      	subs	r0, #1
 666:	f000 0003 	and.w	r0, r0, #3
 66a:	4408      	add	r0, r1
 66c:	9004      	str	r0, [sp, #16]
 66e:	9309      	str	r3, [sp, #36]	; 0x24
 670:	f8cd 80e8 	str.w	r8, [sp, #232]	; 0xe8
 674:	4659      	mov	r1, fp
 676:	e9cd 8838 	strd	r8, r8, [sp, #224]	; 0xe0
 67a:	2003      	movs	r0, #3
 67c:	f8cd a0fc 	str.w	sl, [sp, #252]	; 0xfc
 680:	df00      	svc	0
 682:	2800      	cmp	r0, #0
 684:	d0f4      	beq.n	670 <iot_image::board::edge::common::run+0x128>
 686:	4605      	mov	r5, r0
 688:	f44f 407f 	mov.w	r0, #65280	; 0xff00
 68c:	ea00 2015 	and.w	r0, r0, r5, lsr #8
 690:	b2a9      	uxth	r1, r5
 692:	ea40 2411 	orr.w	r4, r0, r1, lsr #8
 696:	b2ea      	uxtb	r2, r5
 698:	ea4f 6c15 	mov.w	ip, r5, lsr #24
 69c:	2a07      	cmp	r2, #7
 69e:	f000 80ab 	beq.w	7f8 <iot_image::board::edge::common::run+0x2b0>
 6a2:	2a08      	cmp	r2, #8
 6a4:	f000 8076 	beq.w	794 <iot_image::board::edge::common::run+0x24c>
 6a8:	2a09      	cmp	r2, #9
 6aa:	bf08      	it	eq
 6ac:	ebb8 6f15 	cmpeq.w	r8, r5, lsr #24
 6b0:	f040 80dd 	bne.w	86e <iot_image::board::edge::common::run+0x326>
 6b4:	980a      	ldr	r0, [sp, #40]	; 0x28
 6b6:	b2c0      	uxtb	r0, r0
 6b8:	2802      	cmp	r0, #2
 6ba:	bf1c      	itt	ne
 6bc:	9809      	ldrne	r0, [sp, #36]	; 0x24
 6be:	f010 0001 	andsne.w	r0, r0, #1
 6c2:	f000 80d4 	beq.w	86e <iot_image::board::edge::common::run+0x326>
 6c6:	9808      	ldr	r0, [sp, #32]
 6c8:	4284      	cmp	r4, r0
 6ca:	f040 80d0 	bne.w	86e <iot_image::board::edge::common::run+0x326>
 6ce:	ab36      	add	r3, sp, #216	; 0xd8
 6d0:	2000      	movs	r0, #0
 6d2:	2100      	movs	r1, #0
 6d4:	5c5a      	ldrb	r2, [r3, r1]
 6d6:	3101      	adds	r1, #1
 6d8:	2904      	cmp	r1, #4
 6da:	4410      	add	r0, r2
 6dc:	d1fa      	bne.n	6d4 <iot_image::board::edge::common::run+0x18c>
 6de:	9905      	ldr	r1, [sp, #20]
 6e0:	f827 0c22 	strh.w	r0, [r7, #-34]
 6e4:	b280      	uxth	r0, r0
 6e6:	b289      	uxth	r1, r1
 6e8:	4281      	cmp	r1, r0
 6ea:	f040 82b7 	bne.w	c5c <iot_image::board::edge::common::run+0x714>
 6ee:	f8cd 80e8 	str.w	r8, [sp, #232]	; 0xe8
 6f2:	4659      	mov	r1, fp
 6f4:	e9cd 8838 	strd	r8, r8, [sp, #224]	; 0xe0
 6f8:	200a      	movs	r0, #10
 6fa:	f8cd a0fc 	str.w	sl, [sp, #252]	; 0xfc
 6fe:	df00      	svc	0
 700:	2800      	cmp	r0, #0
 702:	f000 82b3 	beq.w	c6c <iot_image::board::edge::common::run+0x724>
 706:	4604      	mov	r4, r0
 708:	f64f 7000 	movw	r0, #65280	; 0xff00
 70c:	f2c0 00ff 	movt	r0, #255	; 0xff
 710:	ae3e      	add	r6, sp, #248	; 0xf8
 712:	4028      	ands	r0, r5
 714:	9009      	str	r0, [sp, #36]	; 0x24
 716:	f040 002d 	orr.w	r0, r0, #45	; 0x2d
 71a:	9038      	str	r0, [sp, #224]	; 0xe0
 71c:	2500      	movs	r5, #0
 71e:	f8cd a0fc 	str.w	sl, [sp, #252]	; 0xfc
 722:	9838      	ldr	r0, [sp, #224]	; 0xe0
 724:	4659      	mov	r1, fp
 726:	903e      	str	r0, [sp, #248]	; 0xf8
 728:	2004      	movs	r0, #4
 72a:	953a      	str	r5, [sp, #232]	; 0xe8
 72c:	9039      	str	r0, [sp, #228]	; 0xe4
 72e:	9638      	str	r6, [sp, #224]	; 0xe0
 730:	df00      	svc	0
 732:	9438      	str	r4, [sp, #224]	; 0xe0
 734:	2404      	movs	r4, #4
 736:	953a      	str	r5, [sp, #232]	; 0xe8
 738:	4659      	mov	r1, fp
 73a:	9838      	ldr	r0, [sp, #224]	; 0xe0
 73c:	903e      	str	r0, [sp, #248]	; 0xf8
 73e:	2004      	movs	r0, #4
 740:	e9cd 6438 	strd	r6, r4, [sp, #224]	; 0xe0
 744:	f8cd a0fc 	str.w	sl, [sp, #252]	; 0xfc
 748:	df00      	svc	0
 74a:	953a      	str	r5, [sp, #232]	; 0xe8
 74c:	e9cd 5538 	strd	r5, r5, [sp, #224]	; 0xe0
 750:	4659      	mov	r1, fp
 752:	f8cd a0fc 	str.w	sl, [sp, #252]	; 0xfc
 756:	2007      	movs	r0, #7
 758:	df00      	svc	0
 75a:	9038      	str	r0, [sp, #224]	; 0xe0
 75c:	953a      	str	r5, [sp, #232]	; 0xe8
 75e:	4659      	mov	r1, fp
 760:	9838      	ldr	r0, [sp, #224]	; 0xe0
 762:	e9cd 0a3e 	strd	r0, sl, [sp, #248]	; 0xf8
 766:	2004      	movs	r0, #4
 768:	e9cd 6438 	strd	r6, r4, [sp, #224]	; 0xe0
 76c:	df00      	svc	0
 76e:	9802      	ldr	r0, [sp, #8]
 770:	9909      	ldr	r1, [sp, #36]	; 0x24
 772:	4308      	orrs	r0, r1
 774:	4659      	mov	r1, fp
 776:	f040 002c 	orr.w	r0, r0, #44	; 0x2c
 77a:	9038      	str	r0, [sp, #224]	; 0xe0
 77c:	953a      	str	r5, [sp, #232]	; 0xe8
 77e:	9838      	ldr	r0, [sp, #224]	; 0xe0
 780:	903e      	str	r0, [sp, #248]	; 0xf8
 782:	2000      	movs	r0, #0
 784:	9009      	str	r0, [sp, #36]	; 0x24
 786:	2004      	movs	r0, #4
 788:	e9cd 6438 	strd	r6, r4, [sp, #224]	; 0xe0
 78c:	f8cd a0fc 	str.w	sl, [sp, #252]	; 0xfc
 790:	df00      	svc	0
 792:	e76d      	b.n	670 <iot_image::board::edge::common::run+0x128>
 794:	980a      	ldr	r0, [sp, #40]	; 0x28
 796:	b2c1      	uxtb	r1, r0
 798:	2902      	cmp	r1, #2
 79a:	d068      	beq.n	86e <iot_image::board::edge::common::run+0x326>
 79c:	9809      	ldr	r0, [sp, #36]	; 0x24
 79e:	07c0      	lsls	r0, r0, #31
 7a0:	d165      	bne.n	86e <iot_image::board::edge::common::run+0x326>
 7a2:	9808      	ldr	r0, [sp, #32]
 7a4:	4284      	cmp	r4, r0
 7a6:	bf08      	it	eq
 7a8:	4561      	cmpeq	r1, ip
 7aa:	d160      	bne.n	86e <iot_image::board::edge::common::run+0x326>
 7ac:	9a06      	ldr	r2, [sp, #24]
 7ae:	7811      	ldrb	r1, [r2, #0]
 7b0:	7850      	ldrb	r0, [r2, #1]
 7b2:	2901      	cmp	r1, #1
 7b4:	f882 8000 	strb.w	r8, [r2]
 7b8:	d104      	bne.n	7c4 <iot_image::board::edge::common::run+0x27c>
 7ba:	9904      	ldr	r1, [sp, #16]
 7bc:	7809      	ldrb	r1, [r1, #0]
 7be:	4288      	cmp	r0, r1
 7c0:	f000 8197 	beq.w	af2 <iot_image::board::edge::common::run+0x5aa>
 7c4:	f64f 7000 	movw	r0, #65280	; 0xff00
 7c8:	21ff      	movs	r1, #255	; 0xff
 7ca:	f2c0 00ff 	movt	r0, #255	; 0xff
 7ce:	f2c0 7100 	movt	r1, #1792	; 0x700
 7d2:	4028      	ands	r0, r5
 7d4:	4408      	add	r0, r1
 7d6:	4659      	mov	r1, fp
 7d8:	f100 7080 	add.w	r0, r0, #16777216	; 0x1000000
 7dc:	9038      	str	r0, [sp, #224]	; 0xe0
 7de:	f8cd 80e8 	str.w	r8, [sp, #232]	; 0xe8
 7e2:	9838      	ldr	r0, [sp, #224]	; 0xe0
 7e4:	903e      	str	r0, [sp, #248]	; 0xf8
 7e6:	2004      	movs	r0, #4
 7e8:	9039      	str	r0, [sp, #228]	; 0xe4
 7ea:	a83e      	add	r0, sp, #248	; 0xf8
 7ec:	9038      	str	r0, [sp, #224]	; 0xe0
 7ee:	2004      	movs	r0, #4
 7f0:	f8cd a0fc 	str.w	sl, [sp, #252]	; 0xfc
 7f4:	df00      	svc	0
 7f6:	e73b      	b.n	670 <iot_image::board::edge::common::run+0x128>
 7f8:	980a      	ldr	r0, [sp, #40]	; 0x28
 7fa:	b2c0      	uxtb	r0, r0
 7fc:	2802      	cmp	r0, #2
 7fe:	d136      	bne.n	86e <iot_image::board::edge::common::run+0x326>
 800:	ab35      	add	r3, sp, #212	; 0xd4
 802:	21a0      	movs	r1, #160	; 0xa0
 804:	4648      	mov	r0, r9
 806:	b1c1      	cbz	r1, 83a <iot_image::board::edge::common::run+0x2f2>
 808:	f830 2b50 	ldrh.w	r2, [r0], #80
 80c:	3950      	subs	r1, #80	; 0x50
 80e:	42a2      	cmp	r2, r4
 810:	d1f9      	bne.n	806 <iot_image::board::edge::common::run+0x2be>
 812:	f810 1c4e 	ldrb.w	r1, [r0, #-78]
 816:	2901      	cmp	r1, #1
 818:	d10f      	bne.n	83a <iot_image::board::edge::common::run+0x2f2>
 81a:	f810 9c4d 	ldrb.w	r9, [r0, #-77]
 81e:	f1b9 0f7d 	cmp.w	r9, #125	; 0x7d
 822:	d80a      	bhi.n	83a <iot_image::board::edge::common::run+0x2f2>
 824:	2600      	movs	r6, #0
 826:	2104      	movs	r1, #4
 828:	f813 2016 	ldrb.w	r2, [r3, r6, lsl #1]
 82c:	2a01      	cmp	r2, #1
 82e:	f040 8184 	bne.w	b3a <iot_image::board::edge::common::run+0x5f2>
 832:	3902      	subs	r1, #2
 834:	f106 0601 	add.w	r6, r6, #1
 838:	d1f6      	bne.n	828 <iot_image::board::edge::common::run+0x2e0>
 83a:	f64f 7000 	movw	r0, #65280	; 0xff00
 83e:	21ff      	movs	r1, #255	; 0xff
 840:	f2c0 00ff 	movt	r0, #255	; 0xff
 844:	f2c0 7100 	movt	r1, #1792	; 0x700
 848:	4028      	ands	r0, r5
 84a:	4308      	orrs	r0, r1
 84c:	9038      	str	r0, [sp, #224]	; 0xe0
 84e:	f8cd 80e8 	str.w	r8, [sp, #232]	; 0xe8
 852:	4659      	mov	r1, fp
 854:	9838      	ldr	r0, [sp, #224]	; 0xe0
 856:	903e      	str	r0, [sp, #248]	; 0xf8
 858:	2004      	movs	r0, #4
 85a:	9039      	str	r0, [sp, #228]	; 0xe4
 85c:	a83e      	add	r0, sp, #248	; 0xf8
 85e:	9038      	str	r0, [sp, #224]	; 0xe0
 860:	2004      	movs	r0, #4
 862:	f8cd a0fc 	str.w	sl, [sp, #252]	; 0xfc
 866:	df00      	svc	0
 868:	f8dd 901c 	ldr.w	r9, [sp, #28]
 86c:	e700      	b.n	670 <iot_image::board::edge::common::run+0x128>
 86e:	2c00      	cmp	r4, #0
 870:	f000 80fd 	beq.w	a6e <iot_image::board::edge::common::run+0x526>
 874:	2a01      	cmp	r2, #1
 876:	d141      	bne.n	8fc <iot_image::board::edge::common::run+0x3b4>
 878:	f8bd 10d0 	ldrh.w	r1, [sp, #208]	; 0xd0
 87c:	f64f 70ff 	movw	r0, #65535	; 0xffff
 880:	22ff      	movs	r2, #255	; 0xff
 882:	4281      	cmp	r1, r0
 884:	f000 80f4 	beq.w	a70 <iot_image::board::edge::common::run+0x528>
 888:	3101      	adds	r1, #1
 88a:	42a1      	cmp	r1, r4
 88c:	bf08      	it	eq
 88e:	ebb8 6f55 	cmpeq.w	r8, r5, lsr #25
 892:	f040 80ed 	bne.w	a70 <iot_image::board::edge::common::run+0x528>
 896:	eb0c 008c 	add.w	r0, ip, ip, lsl #2
 89a:	a90c      	add	r1, sp, #48	; 0x30
 89c:	eb01 1000 	add.w	r0, r1, r0, lsl #4
 8a0:	f8b0 1048 	ldrh.w	r1, [r0, #72]	; 0x48
 8a4:	2900      	cmp	r1, #0
 8a6:	f040 80e3 	bne.w	a70 <iot_image::board::edge::common::run+0x528>
 8aa:	f890 103a 	ldrb.w	r1, [r0, #58]	; 0x3a
 8ae:	2902      	cmp	r1, #2
 8b0:	bf04      	itt	eq
 8b2:	f890 1044 	ldrbeq.w	r1, [r0, #68]	; 0x44
 8b6:	2900      	cmpeq	r1, #0
 8b8:	f040 80da 	bne.w	a70 <iot_image::board::edge::common::run+0x528>
 8bc:	6c01      	ldr	r1, [r0, #64]	; 0x40
 8be:	3101      	adds	r1, #1
 8c0:	f000 80d6 	beq.w	a70 <iot_image::board::edge::common::run+0x528>
 8c4:	6982      	ldr	r2, [r0, #24]
 8c6:	2601      	movs	r6, #1
 8c8:	6bc3      	ldr	r3, [r0, #60]	; 0x3c
 8ca:	2a00      	cmp	r2, #0
 8cc:	f880 6044 	strb.w	r6, [r0, #68]	; 0x44
 8d0:	6401      	str	r1, [r0, #64]	; 0x40
 8d2:	f8c0 8018 	str.w	r8, [r0, #24]
 8d6:	f000 81d0 	beq.w	c7a <iot_image::board::edge::common::run+0x732>
 8da:	f882 8000 	strb.w	r8, [r2]
 8de:	e9c0 1300 	strd	r1, r3, [r0]
 8e2:	f880 803a 	strb.w	r8, [r0, #58]	; 0x3a
 8e6:	8706      	strh	r6, [r0, #56]	; 0x38
 8e8:	e9c0 130c 	strd	r1, r3, [r0, #48]	; 0x30
 8ec:	f8a0 804c 	strh.w	r8, [r0, #76]	; 0x4c
 8f0:	f8a0 4048 	strh.w	r4, [r0, #72]	; 0x48
 8f4:	6082      	str	r2, [r0, #8]
 8f6:	f8ad 40d0 	strh.w	r4, [sp, #208]	; 0xd0
 8fa:	e0f7      	b.n	aec <iot_image::board::edge::common::run+0x5a4>
 8fc:	23a0      	movs	r3, #160	; 0xa0
 8fe:	4649      	mov	r1, r9
 900:	2b00      	cmp	r3, #0
 902:	f000 80b4 	beq.w	a6e <iot_image::board::edge::common::run+0x526>
 906:	460e      	mov	r6, r1
 908:	f101 0050 	add.w	r0, r1, #80	; 0x50
 90c:	f836 1948 	ldrh.w	r1, [r6], #-72
 910:	3b50      	subs	r3, #80	; 0x50
 912:	42a1      	cmp	r1, r4
 914:	4601      	mov	r1, r0
 916:	d1f3      	bne.n	900 <iot_image::board::edge::common::run+0x3b8>
 918:	1e91      	subs	r1, r2, #2
 91a:	2904      	cmp	r1, #4
 91c:	f200 80a7 	bhi.w	a6e <iot_image::board::edge::common::run+0x526>
 920:	e8df f001 	tbb	[pc, r1]
 924:	49277103 	.word	0x49277103
 928:	0018      	.short	0x0018
 92a:	0e68      	lsrs	r0, r5, #25
 92c:	22ff      	movs	r2, #255	; 0xff
 92e:	283e      	cmp	r0, #62	; 0x3e
 930:	f200 809e 	bhi.w	a70 <iot_image::board::edge::common::run+0x528>
 934:	f896 004c 	ldrb.w	r0, [r6, #76]	; 0x4c
 938:	07c0      	lsls	r0, r0, #31
 93a:	f040 8099 	bne.w	a70 <iot_image::board::edge::common::run+0x528>
 93e:	6830      	ldr	r0, [r6, #0]
 940:	2800      	cmp	r0, #0
 942:	f000 8095 	beq.w	a70 <iot_image::board::edge::common::run+0x528>
 946:	68b0      	ldr	r0, [r6, #8]
 948:	f880 c000 	strb.w	ip, [r0]
 94c:	2001      	movs	r0, #1
 94e:	f886 004c 	strb.w	r0, [r6, #76]	; 0x4c
 952:	e06c      	b.n	a2e <iot_image::board::edge::common::run+0x4e6>
 954:	f896 003a 	ldrb.w	r0, [r6, #58]	; 0x3a
 958:	2802      	cmp	r0, #2
 95a:	f000 8088 	beq.w	a6e <iot_image::board::edge::common::run+0x526>
 95e:	f896 0038 	ldrb.w	r0, [r6, #56]	; 0x38
 962:	f886 8038 	strb.w	r8, [r6, #56]	; 0x38
 966:	2801      	cmp	r0, #1
 968:	f040 8081 	bne.w	a6e <iot_image::board::edge::common::run+0x526>
 96c:	69b0      	ldr	r0, [r6, #24]
 96e:	b9e0      	cbnz	r0, 9aa <iot_image::board::edge::common::run+0x462>
 970:	e05d      	b.n	a2e <iot_image::board::edge::common::run+0x4e6>
 972:	e9d6 3203 	ldrd	r3, r2, [r6, #12]
 976:	6970      	ldr	r0, [r6, #20]
 978:	2b00      	cmp	r3, #0
 97a:	f8c6 800c 	str.w	r8, [r6, #12]
 97e:	d076      	beq.n	a6e <iot_image::board::edge::common::run+0x526>
 980:	f896 103a 	ldrb.w	r1, [r6, #58]	; 0x3a
 984:	2902      	cmp	r1, #2
 986:	f000 815d 	beq.w	c44 <iot_image::board::edge::common::run+0x6fc>
 98a:	6b31      	ldr	r1, [r6, #48]	; 0x30
 98c:	4299      	cmp	r1, r3
 98e:	f040 8159 	bne.w	c44 <iot_image::board::edge::common::run+0x6fc>
 992:	6b71      	ldr	r1, [r6, #52]	; 0x34
 994:	4291      	cmp	r1, r2
 996:	bf04      	itt	eq
 998:	69b1      	ldreq	r1, [r6, #24]
 99a:	2900      	cmpeq	r1, #0
 99c:	f040 8152 	bne.w	c44 <iot_image::board::edge::common::run+0x6fc>
 9a0:	61b0      	str	r0, [r6, #24]
 9a2:	f896 0038 	ldrb.w	r0, [r6, #56]	; 0x38
 9a6:	2800      	cmp	r0, #0
 9a8:	d141      	bne.n	a2e <iot_image::board::edge::common::run+0x4e6>
 9aa:	2002      	movs	r0, #2
 9ac:	f886 8044 	strb.w	r8, [r6, #68]	; 0x44
 9b0:	f886 003a 	strb.w	r0, [r6, #58]	; 0x3a
 9b4:	e03b      	b.n	a2e <iot_image::board::edge::common::run+0x4e6>
 9b6:	f896 004c 	ldrb.w	r0, [r6, #76]	; 0x4c
 9ba:	2800      	cmp	r0, #0
 9bc:	d057      	beq.n	a6e <iot_image::board::edge::common::run+0x526>
 9be:	f896 004d 	ldrb.w	r0, [r6, #77]	; 0x4d
 9c2:	2800      	cmp	r0, #0
 9c4:	d153      	bne.n	a6e <iot_image::board::edge::common::run+0x526>
 9c6:	f896 003a 	ldrb.w	r0, [r6, #58]	; 0x3a
 9ca:	2802      	cmp	r0, #2
 9cc:	d04f      	beq.n	a6e <iot_image::board::edge::common::run+0x526>
 9ce:	6af0      	ldr	r0, [r6, #44]	; 0x2c
 9d0:	2801      	cmp	r0, #1
 9d2:	f200 8140 	bhi.w	c56 <iot_image::board::edge::common::run+0x70e>
 9d6:	f106 011c 	add.w	r1, r6, #28
 9da:	f851 2030 	ldr.w	r2, [r1, r0, lsl #3]
 9de:	2a00      	cmp	r2, #0
 9e0:	bf18      	it	ne
 9e2:	f1c0 0001 	rsbne	r0, r0, #1
 9e6:	f851 2030 	ldr.w	r2, [r1, r0, lsl #3]
 9ea:	2a00      	cmp	r2, #0
 9ec:	d13f      	bne.n	a6e <iot_image::board::edge::common::run+0x526>
 9ee:	eb01 00c0 	add.w	r0, r1, r0, lsl #3
 9f2:	e9d6 230c 	ldrd	r2, r3, [r6, #48]	; 0x30
 9f6:	e9c0 2300 	strd	r2, r3, [r0]
 9fa:	2001      	movs	r0, #1
 9fc:	f886 0039 	strb.w	r0, [r6, #57]	; 0x39
 a00:	f886 004d 	strb.w	r0, [r6, #77]	; 0x4d
 a04:	e013      	b.n	a2e <iot_image::board::edge::common::run+0x4e6>
 a06:	f896 004c 	ldrb.w	r0, [r6, #76]	; 0x4c
 a0a:	b940      	cbnz	r0, a1e <iot_image::board::edge::common::run+0x4d6>
 a0c:	f896 003a 	ldrb.w	r0, [r6, #58]	; 0x3a
 a10:	22ff      	movs	r2, #255	; 0xff
 a12:	2802      	cmp	r0, #2
 a14:	d02c      	beq.n	a70 <iot_image::board::edge::common::run+0x528>
 a16:	f896 0038 	ldrb.w	r0, [r6, #56]	; 0x38
 a1a:	07c0      	lsls	r0, r0, #31
 a1c:	d128      	bne.n	a70 <iot_image::board::edge::common::run+0x528>
 a1e:	e896 0007 	ldmia.w	r6, {r0, r1, r2}
 a22:	f8c6 8000 	str.w	r8, [r6]
 a26:	b310      	cbz	r0, a6e <iot_image::board::edge::common::run+0x526>
 a28:	f106 030c 	add.w	r3, r6, #12
 a2c:	c307      	stmia	r3!, {r0, r1, r2}
 a2e:	6af0      	ldr	r0, [r6, #44]	; 0x2c
 a30:	2801      	cmp	r0, #1
 a32:	f200 8110 	bhi.w	c56 <iot_image::board::edge::common::run+0x70e>
 a36:	eb06 00c0 	add.w	r0, r6, r0, lsl #3
 a3a:	e9d0 2307 	ldrd	r2, r3, [r0, #28]
 a3e:	f8c0 801c 	str.w	r8, [r0, #28]
 a42:	b36a      	cbz	r2, aa0 <iot_image::board::edge::common::run+0x558>
 a44:	6af0      	ldr	r0, [r6, #44]	; 0x2c
 a46:	f1c0 0001 	rsb	r0, r0, #1
 a4a:	62f0      	str	r0, [r6, #44]	; 0x2c
 a4c:	f896 003a 	ldrb.w	r0, [r6, #58]	; 0x3a
 a50:	2802      	cmp	r0, #2
 a52:	d046      	beq.n	ae2 <iot_image::board::edge::common::run+0x59a>
 a54:	6b71      	ldr	r1, [r6, #52]	; 0x34
 a56:	428b      	cmp	r3, r1
 a58:	bf04      	itt	eq
 a5a:	6b31      	ldreq	r1, [r6, #48]	; 0x30
 a5c:	428a      	cmpeq	r2, r1
 a5e:	d123      	bne.n	aa8 <iot_image::board::edge::common::run+0x560>
 a60:	2001      	movs	r0, #1
 a62:	f886 003a 	strb.w	r0, [r6, #58]	; 0x3a
 a66:	f896 0038 	ldrb.w	r0, [r6, #56]	; 0x38
 a6a:	bb10      	cbnz	r0, ab2 <iot_image::board::edge::common::run+0x56a>
 a6c:	e02d      	b.n	aca <iot_image::board::edge::common::run+0x582>
 a6e:	22ff      	movs	r2, #255	; 0xff
 a70:	f64f 7000 	movw	r0, #65280	; 0xff00
 a74:	b2d1      	uxtb	r1, r2
 a76:	f2c0 00ff 	movt	r0, #255	; 0xff
 a7a:	4028      	ands	r0, r5
 a7c:	ea40 6005 	orr.w	r0, r0, r5, lsl #24
 a80:	4308      	orrs	r0, r1
 a82:	9038      	str	r0, [sp, #224]	; 0xe0
 a84:	f8cd 80e8 	str.w	r8, [sp, #232]	; 0xe8
 a88:	4659      	mov	r1, fp
 a8a:	9838      	ldr	r0, [sp, #224]	; 0xe0
 a8c:	903e      	str	r0, [sp, #248]	; 0xf8
 a8e:	2004      	movs	r0, #4
 a90:	9039      	str	r0, [sp, #228]	; 0xe4
 a92:	a83e      	add	r0, sp, #248	; 0xf8
 a94:	9038      	str	r0, [sp, #224]	; 0xe0
 a96:	2004      	movs	r0, #4
 a98:	f8cd a0fc 	str.w	sl, [sp, #252]	; 0xfc
 a9c:	df00      	svc	0
 a9e:	e5e7      	b.n	670 <iot_image::board::edge::common::run+0x128>
 aa0:	f896 003a 	ldrb.w	r0, [r6, #58]	; 0x3a
 aa4:	2802      	cmp	r0, #2
 aa6:	d01c      	beq.n	ae2 <iot_image::board::edge::common::run+0x59a>
 aa8:	f896 1038 	ldrb.w	r1, [r6, #56]	; 0x38
 aac:	b169      	cbz	r1, aca <iot_image::board::edge::common::run+0x582>
 aae:	07c0      	lsls	r0, r0, #31
 ab0:	d01c      	beq.n	aec <iot_image::board::edge::common::run+0x5a4>
 ab2:	69b0      	ldr	r0, [r6, #24]
 ab4:	b1d0      	cbz	r0, aec <iot_image::board::edge::common::run+0x5a4>
 ab6:	2102      	movs	r1, #2
 ab8:	f886 8044 	strb.w	r8, [r6, #68]	; 0x44
 abc:	f886 103a 	strb.w	r1, [r6, #58]	; 0x3a
 ac0:	224b      	movs	r2, #75	; 0x4b
 ac2:	7800      	ldrb	r0, [r0, #0]
 ac4:	2301      	movs	r3, #1
 ac6:	214a      	movs	r1, #74	; 0x4a
 ac8:	e005      	b.n	ad6 <iot_image::board::edge::common::run+0x58e>
 aca:	69b0      	ldr	r0, [r6, #24]
 acc:	b170      	cbz	r0, aec <iot_image::board::edge::common::run+0x5a4>
 ace:	2000      	movs	r0, #0
 ad0:	2244      	movs	r2, #68	; 0x44
 ad2:	2302      	movs	r3, #2
 ad4:	213a      	movs	r1, #58	; 0x3a
 ad6:	5473      	strb	r3, [r6, r1]
 ad8:	54b0      	strb	r0, [r6, r2]
 ada:	f896 003a 	ldrb.w	r0, [r6, #58]	; 0x3a
 ade:	2802      	cmp	r0, #2
 ae0:	d104      	bne.n	aec <iot_image::board::edge::common::run+0x5a4>
 ae2:	f896 004a 	ldrb.w	r0, [r6, #74]	; 0x4a
 ae6:	b908      	cbnz	r0, aec <iot_image::board::edge::common::run+0x5a4>
 ae8:	f8a6 8048 	strh.w	r8, [r6, #72]	; 0x48
 aec:	f045 0280 	orr.w	r2, r5, #128	; 0x80
 af0:	e7be      	b.n	a70 <iot_image::board::edge::common::run+0x528>
 af2:	9801      	ldr	r0, [sp, #4]
 af4:	f64f 7100 	movw	r1, #65280	; 0xff00
 af8:	9c0a      	ldr	r4, [sp, #40]	; 0x28
 afa:	f2c0 01ff 	movt	r1, #255	; 0xff
 afe:	4029      	ands	r1, r5
 b00:	4060      	eors	r0, r4
 b02:	07c0      	lsls	r0, r0, #31
 b04:	4620      	mov	r0, r4
 b06:	bf18      	it	ne
 b08:	f040 0002 	orrne.w	r0, r0, #2
 b0c:	ea41 6000 	orr.w	r0, r1, r0, lsl #24
 b10:	4659      	mov	r1, fp
 b12:	f040 002e 	orr.w	r0, r0, #46	; 0x2e
 b16:	9038      	str	r0, [sp, #224]	; 0xe0
 b18:	f8cd 80e8 	str.w	r8, [sp, #232]	; 0xe8
 b1c:	9838      	ldr	r0, [sp, #224]	; 0xe0
 b1e:	903e      	str	r0, [sp, #248]	; 0xf8
 b20:	2004      	movs	r0, #4
 b22:	9039      	str	r0, [sp, #228]	; 0xe4
 b24:	a83e      	add	r0, sp, #248	; 0xf8
 b26:	9038      	str	r0, [sp, #224]	; 0xe0
 b28:	2004      	movs	r0, #4
 b2a:	f8cd a0fc 	str.w	sl, [sp, #252]	; 0xfc
 b2e:	df00      	svc	0
 b30:	9401      	str	r4, [sp, #4]
 b32:	2002      	movs	r0, #2
 b34:	9b09      	ldr	r3, [sp, #36]	; 0x24
 b36:	900a      	str	r0, [sp, #40]	; 0x28
 b38:	e599      	b.n	66e <iot_image::board::edge::common::run+0x126>
 b3a:	2101      	movs	r1, #1
 b3c:	aa36      	add	r2, sp, #216	; 0xd8
 b3e:	f803 1016 	strb.w	r1, [r3, r6, lsl #1]
 b42:	f1b9 0f4f 	cmp.w	r9, #79	; 0x4f
 b46:	9903      	ldr	r1, [sp, #12]
 b48:	f800 8c4e 	strb.w	r8, [r0, #-78]
 b4c:	f820 8c50 	strh.w	r8, [r0, #-80]
 b50:	eb03 0046 	add.w	r0, r3, r6, lsl #1
 b54:	f812 c001 	ldrb.w	ip, [r2, r1]
 b58:	f880 9001 	strb.w	r9, [r0, #1]
 b5c:	9805      	ldr	r0, [sp, #20]
 b5e:	f802 9001 	strb.w	r9, [r2, r1]
 b62:	eba0 000c 	sub.w	r0, r0, ip
 b66:	4448      	add	r0, r9
 b68:	9005      	str	r0, [sp, #20]
 b6a:	f8ad 00dc 	strh.w	r0, [sp, #220]	; 0xdc
 b6e:	f04f 0000 	mov.w	r0, #0
 b72:	bf88      	it	hi
 b74:	2001      	movhi	r0, #1
 b76:	9009      	str	r0, [sp, #36]	; 0x24
 b78:	1c48      	adds	r0, r1, #1
 b7a:	f1b9 0f4f 	cmp.w	r9, #79	; 0x4f
 b7e:	f000 0003 	and.w	r0, r0, #3
 b82:	9003      	str	r0, [sp, #12]
 b84:	d930      	bls.n	be8 <iot_image::board::edge::common::run+0x6a0>
 b86:	f64f 7000 	movw	r0, #65280	; 0xff00
 b8a:	e9cd 8839 	strd	r8, r8, [sp, #228]	; 0xe4
 b8e:	f2c0 00ff 	movt	r0, #255	; 0xff
 b92:	4005      	ands	r5, r0
 b94:	f045 0009 	orr.w	r0, r5, #9
 b98:	9038      	str	r0, [sp, #224]	; 0xe0
 b9a:	f8cd a0fc 	str.w	sl, [sp, #252]	; 0xfc
 b9e:	4659      	mov	r1, fp
 ba0:	2001      	movs	r0, #1
 ba2:	df00      	svc	0
 ba4:	900a      	str	r0, [sp, #40]	; 0x28
 ba6:	ea45 6009 	orr.w	r0, r5, r9, lsl #24
 baa:	f04f 0904 	mov.w	r9, #4
 bae:	f040 0029 	orr.w	r0, r0, #41	; 0x29
 bb2:	9038      	str	r0, [sp, #224]	; 0xe0
 bb4:	f8cd 80e8 	str.w	r8, [sp, #232]	; 0xe8
 bb8:	ad3e      	add	r5, sp, #248	; 0xf8
 bba:	9838      	ldr	r0, [sp, #224]	; 0xe0
 bbc:	4659      	mov	r1, fp
 bbe:	903e      	str	r0, [sp, #248]	; 0xf8
 bc0:	2004      	movs	r0, #4
 bc2:	f8cd 90e4 	str.w	r9, [sp, #228]	; 0xe4
 bc6:	9538      	str	r5, [sp, #224]	; 0xe0
 bc8:	f8cd a0fc 	str.w	sl, [sp, #252]	; 0xfc
 bcc:	df00      	svc	0
 bce:	980a      	ldr	r0, [sp, #40]	; 0x28
 bd0:	4659      	mov	r1, fp
 bd2:	9038      	str	r0, [sp, #224]	; 0xe0
 bd4:	f8cd 80e8 	str.w	r8, [sp, #232]	; 0xe8
 bd8:	9838      	ldr	r0, [sp, #224]	; 0xe0
 bda:	e9cd 0a3e 	strd	r0, sl, [sp, #248]	; 0xf8
 bde:	2004      	movs	r0, #4
 be0:	e9cd 5938 	strd	r5, r9, [sp, #224]	; 0xe0
 be4:	df00      	svc	0
 be6:	e025      	b.n	c34 <iot_image::board::edge::common::run+0x6ec>
 be8:	f64f 7000 	movw	r0, #65280	; 0xff00
 bec:	4659      	mov	r1, fp
 bee:	f2c0 00ff 	movt	r0, #255	; 0xff
 bf2:	4005      	ands	r5, r0
 bf4:	ea45 6009 	orr.w	r0, r5, r9, lsl #24
 bf8:	f10d 09f8 	add.w	r9, sp, #248	; 0xf8
 bfc:	f040 0029 	orr.w	r0, r0, #41	; 0x29
 c00:	9038      	str	r0, [sp, #224]	; 0xe0
 c02:	f8cd 80e8 	str.w	r8, [sp, #232]	; 0xe8
 c06:	9838      	ldr	r0, [sp, #224]	; 0xe0
 c08:	903e      	str	r0, [sp, #248]	; 0xf8
 c0a:	2004      	movs	r0, #4
 c0c:	9039      	str	r0, [sp, #228]	; 0xe4
 c0e:	f8cd 90e0 	str.w	r9, [sp, #224]	; 0xe0
 c12:	f8cd a0fc 	str.w	sl, [sp, #252]	; 0xfc
 c16:	df00      	svc	0
 c18:	f045 002a 	orr.w	r0, r5, #42	; 0x2a
 c1c:	9038      	str	r0, [sp, #224]	; 0xe0
 c1e:	f8cd 80e8 	str.w	r8, [sp, #232]	; 0xe8
 c22:	4659      	mov	r1, fp
 c24:	9838      	ldr	r0, [sp, #224]	; 0xe0
 c26:	903e      	str	r0, [sp, #248]	; 0xf8
 c28:	2004      	movs	r0, #4
 c2a:	e9cd 9038 	strd	r9, r0, [sp, #224]	; 0xe0
 c2e:	f8cd a0fc 	str.w	sl, [sp, #252]	; 0xfc
 c32:	df00      	svc	0
 c34:	9b09      	ldr	r3, [sp, #36]	; 0x24
 c36:	a835      	add	r0, sp, #212	; 0xd4
 c38:	930a      	str	r3, [sp, #40]	; 0x28
 c3a:	a936      	add	r1, sp, #216	; 0xd8
 c3c:	9408      	str	r4, [sp, #32]
 c3e:	f8dd 901c 	ldr.w	r9, [sp, #28]
 c42:	e506      	b.n	652 <iot_image::board::edge::common::run+0x10a>
 c44:	f640 50a4 	movw	r0, #3492	; 0xda4
 c48:	2109      	movs	r1, #9
 c4a:	f2c0 0000 	movt	r0, #0
 c4e:	f000 f84f 	bl	cf0 <core::option::expect_failed>
 c52:	f000 f844 	bl	cde <core::option::unwrap_failed>
 c56:	2102      	movs	r1, #2
 c58:	f000 f835 	bl	cc6 <core::panicking::panic_bounds_check>
 c5c:	2000      	movs	r0, #0
 c5e:	f1a7 0122 	sub.w	r1, r7, #34	; 0x22
 c62:	9038      	str	r0, [sp, #224]	; 0xe0
 c64:	a837      	add	r0, sp, #220	; 0xdc
 c66:	aa38      	add	r2, sp, #224	; 0xe0
 c68:	f7ff fa3a 	bl	e0 <core::panicking::assert_failed>
 c6c:	f640 602d 	movw	r0, #3629	; 0xe2d
 c70:	211e      	movs	r1, #30
 c72:	f2c0 0000 	movt	r0, #0
 c76:	f000 f83b 	bl	cf0 <core::option::expect_failed>
 c7a:	f640 50ad 	movw	r0, #3501	; 0xdad
 c7e:	211e      	movs	r1, #30
 c80:	f2c0 0000 	movt	r0, #0
 c84:	f000 f834 	bl	cf0 <core::option::expect_failed>
