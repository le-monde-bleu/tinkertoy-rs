 548:	b580      	push	{r7, lr}
 54a:	466f      	mov	r7, sp
 54c:	b0bc      	sub	sp, #240	; 0xf0
 54e:	f240 011c 	movw	r1, #28
 552:	2000      	movs	r0, #0
 554:	f827 0cc2 	strh.w	r0, [r7, #-194]
 558:	f2c2 0100 	movt	r1, #8192	; 0x2000
 55c:	680a      	ldr	r2, [r1, #0]
 55e:	1c53      	adds	r3, r2, #1
 560:	f080 8381 	bcs.w	c66 <iot_image::board::edge::common::run+0x71e>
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
 58e:	f080 836a 	bcs.w	c66 <iot_image::board::edge::common::run+0x71e>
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
 5be:	e9cd 0819 	strd	r0, r8, [sp, #100]	; 0x64
 5c2:	f1a7 00c2 	sub.w	r0, r7, #194	; 0xc2
 5c6:	9010      	str	r0, [sp, #64]	; 0x40
 5c8:	3001      	adds	r0, #1
 5ca:	e9cd 282b 	strd	r2, r8, [sp, #172]	; 0xac
 5ce:	2200      	movs	r2, #0
 5d0:	9022      	str	r0, [sp, #136]	; 0x88
 5d2:	a80c      	add	r0, sp, #48	; 0x30
 5d4:	f100 0942 	add.w	r9, r0, #66	; 0x42
 5d8:	9205      	str	r2, [sp, #20]
 5da:	2202      	movs	r2, #2
 5dc:	f88d 10aa 	strb.w	r1, [sp, #170]	; 0xaa
 5e0:	f88d 1062 	strb.w	r1, [sp, #98]	; 0x62
 5e4:	a831      	add	r0, sp, #196	; 0xc4
 5e6:	f10d 0ad0 	add.w	sl, sp, #208	; 0xd0
 5ea:	f10d 0bec 	add.w	fp, sp, #236	; 0xec
 5ee:	a932      	add	r1, sp, #200	; 0xc8
 5f0:	920a      	str	r2, [sp, #40]	; 0x28
 5f2:	2200      	movs	r2, #0
 5f4:	f8ad 80c0 	strh.w	r8, [sp, #192]	; 0xc0
 5f8:	f8cd 80ba 	str.w	r8, [sp, #186]	; 0xba
 5fc:	f88d 80b8 	strb.w	r8, [sp, #184]	; 0xb8
 600:	f88d 80b4 	strb.w	r8, [sp, #180]	; 0xb4
 604:	f8cd 809c 	str.w	r8, [sp, #156]	; 0x9c
 608:	f8cd 8094 	str.w	r8, [sp, #148]	; 0x94
 60c:	f8cd 808c 	str.w	r8, [sp, #140]	; 0x8c
 610:	f8cd 8078 	str.w	r8, [sp, #120]	; 0x78
 614:	f8cd 8072 	str.w	r8, [sp, #114]	; 0x72
 618:	f88d 8070 	strb.w	r8, [sp, #112]	; 0x70
 61c:	f88d 806c 	strb.w	r8, [sp, #108]	; 0x6c
 620:	f8cd 8054 	str.w	r8, [sp, #84]	; 0x54
 624:	f8cd 804c 	str.w	r8, [sp, #76]	; 0x4c
 628:	f8cd 8044 	str.w	r8, [sp, #68]	; 0x44
 62c:	f8cd 8030 	str.w	r8, [sp, #48]	; 0x30
 630:	e9cd 8831 	strd	r8, r8, [sp, #196]	; 0xc4
 634:	f8ad 80cc 	strh.w	r8, [sp, #204]	; 0xcc
 638:	9208      	str	r2, [sp, #32]
 63a:	9203      	str	r2, [sp, #12]
 63c:	9201      	str	r2, [sp, #4]
 63e:	f8cd 901c 	str.w	r9, [sp, #28]
 642:	eb00 0046 	add.w	r0, r0, r6, lsl #1
 646:	9006      	str	r0, [sp, #24]
 648:	9805      	ldr	r0, [sp, #20]
 64a:	f020 0003 	bic.w	r0, r0, #3
 64e:	0580      	lsls	r0, r0, #22
 650:	9002      	str	r0, [sp, #8]
 652:	9803      	ldr	r0, [sp, #12]
 654:	3801      	subs	r0, #1
 656:	f000 0003 	and.w	r0, r0, #3
 65a:	4408      	add	r0, r1
 65c:	9004      	str	r0, [sp, #16]
 65e:	9309      	str	r3, [sp, #36]	; 0x24
 660:	f8cd 80d8 	str.w	r8, [sp, #216]	; 0xd8
 664:	4659      	mov	r1, fp
 666:	e9cd 8834 	strd	r8, r8, [sp, #208]	; 0xd0
 66a:	2003      	movs	r0, #3
 66c:	f8cd a0ec 	str.w	sl, [sp, #236]	; 0xec
 670:	df00      	svc	0
 672:	2800      	cmp	r0, #0
 674:	d0f4      	beq.n	660 <iot_image::board::edge::common::run+0x118>
 676:	4605      	mov	r5, r0
 678:	f44f 407f 	mov.w	r0, #65280	; 0xff00
 67c:	ea00 2015 	and.w	r0, r0, r5, lsr #8
 680:	b2a9      	uxth	r1, r5
 682:	ea40 2411 	orr.w	r4, r0, r1, lsr #8
 686:	b2ea      	uxtb	r2, r5
 688:	ea4f 6c15 	mov.w	ip, r5, lsr #24
 68c:	2a07      	cmp	r2, #7
 68e:	f000 80ab 	beq.w	7e8 <iot_image::board::edge::common::run+0x2a0>
 692:	2a08      	cmp	r2, #8
 694:	f000 8076 	beq.w	784 <iot_image::board::edge::common::run+0x23c>
 698:	2a09      	cmp	r2, #9
 69a:	bf08      	it	eq
 69c:	ebb8 6f15 	cmpeq.w	r8, r5, lsr #24
 6a0:	f040 80dd 	bne.w	85e <iot_image::board::edge::common::run+0x316>
 6a4:	980a      	ldr	r0, [sp, #40]	; 0x28
 6a6:	b2c0      	uxtb	r0, r0
 6a8:	2802      	cmp	r0, #2
 6aa:	bf1c      	itt	ne
 6ac:	9809      	ldrne	r0, [sp, #36]	; 0x24
 6ae:	f010 0001 	andsne.w	r0, r0, #1
 6b2:	f000 80d4 	beq.w	85e <iot_image::board::edge::common::run+0x316>
 6b6:	9808      	ldr	r0, [sp, #32]
 6b8:	4284      	cmp	r4, r0
 6ba:	f040 80d0 	bne.w	85e <iot_image::board::edge::common::run+0x316>
 6be:	ab32      	add	r3, sp, #200	; 0xc8
 6c0:	2000      	movs	r0, #0
 6c2:	2100      	movs	r1, #0
 6c4:	5c5a      	ldrb	r2, [r3, r1]
 6c6:	3101      	adds	r1, #1
 6c8:	2904      	cmp	r1, #4
 6ca:	4410      	add	r0, r2
 6cc:	d1fa      	bne.n	6c4 <iot_image::board::edge::common::run+0x17c>
 6ce:	9905      	ldr	r1, [sp, #20]
 6d0:	f827 0c22 	strh.w	r0, [r7, #-34]
 6d4:	b280      	uxth	r0, r0
 6d6:	b289      	uxth	r1, r1
 6d8:	4281      	cmp	r1, r0
 6da:	f040 82ae 	bne.w	c3a <iot_image::board::edge::common::run+0x6f2>
 6de:	f8cd 80d8 	str.w	r8, [sp, #216]	; 0xd8
 6e2:	4659      	mov	r1, fp
 6e4:	e9cd 8834 	strd	r8, r8, [sp, #208]	; 0xd0
 6e8:	200a      	movs	r0, #10
 6ea:	f8cd a0ec 	str.w	sl, [sp, #236]	; 0xec
 6ee:	df00      	svc	0
 6f0:	2800      	cmp	r0, #0
 6f2:	f000 82aa 	beq.w	c4a <iot_image::board::edge::common::run+0x702>
 6f6:	4604      	mov	r4, r0
 6f8:	f64f 7000 	movw	r0, #65280	; 0xff00
 6fc:	f2c0 00ff 	movt	r0, #255	; 0xff
 700:	ae3a      	add	r6, sp, #232	; 0xe8
 702:	4028      	ands	r0, r5
 704:	9009      	str	r0, [sp, #36]	; 0x24
 706:	f040 002d 	orr.w	r0, r0, #45	; 0x2d
 70a:	9034      	str	r0, [sp, #208]	; 0xd0
 70c:	2500      	movs	r5, #0
 70e:	f8cd a0ec 	str.w	sl, [sp, #236]	; 0xec
 712:	9834      	ldr	r0, [sp, #208]	; 0xd0
 714:	4659      	mov	r1, fp
 716:	903a      	str	r0, [sp, #232]	; 0xe8
 718:	2004      	movs	r0, #4
 71a:	9536      	str	r5, [sp, #216]	; 0xd8
 71c:	9035      	str	r0, [sp, #212]	; 0xd4
 71e:	9634      	str	r6, [sp, #208]	; 0xd0
 720:	df00      	svc	0
 722:	9434      	str	r4, [sp, #208]	; 0xd0
 724:	2404      	movs	r4, #4
 726:	9536      	str	r5, [sp, #216]	; 0xd8
 728:	4659      	mov	r1, fp
 72a:	9834      	ldr	r0, [sp, #208]	; 0xd0
 72c:	903a      	str	r0, [sp, #232]	; 0xe8
 72e:	2004      	movs	r0, #4
 730:	e9cd 6434 	strd	r6, r4, [sp, #208]	; 0xd0
 734:	f8cd a0ec 	str.w	sl, [sp, #236]	; 0xec
 738:	df00      	svc	0
 73a:	9536      	str	r5, [sp, #216]	; 0xd8
 73c:	e9cd 5534 	strd	r5, r5, [sp, #208]	; 0xd0
 740:	4659      	mov	r1, fp
 742:	f8cd a0ec 	str.w	sl, [sp, #236]	; 0xec
 746:	2007      	movs	r0, #7
 748:	df00      	svc	0
 74a:	9034      	str	r0, [sp, #208]	; 0xd0
 74c:	9536      	str	r5, [sp, #216]	; 0xd8
 74e:	4659      	mov	r1, fp
 750:	9834      	ldr	r0, [sp, #208]	; 0xd0
 752:	e9cd 0a3a 	strd	r0, sl, [sp, #232]	; 0xe8
 756:	2004      	movs	r0, #4
 758:	e9cd 6434 	strd	r6, r4, [sp, #208]	; 0xd0
 75c:	df00      	svc	0
 75e:	9802      	ldr	r0, [sp, #8]
 760:	9909      	ldr	r1, [sp, #36]	; 0x24
 762:	4308      	orrs	r0, r1
 764:	4659      	mov	r1, fp
 766:	f040 002c 	orr.w	r0, r0, #44	; 0x2c
 76a:	9034      	str	r0, [sp, #208]	; 0xd0
 76c:	9536      	str	r5, [sp, #216]	; 0xd8
 76e:	9834      	ldr	r0, [sp, #208]	; 0xd0
 770:	903a      	str	r0, [sp, #232]	; 0xe8
 772:	2000      	movs	r0, #0
 774:	9009      	str	r0, [sp, #36]	; 0x24
 776:	2004      	movs	r0, #4
 778:	e9cd 6434 	strd	r6, r4, [sp, #208]	; 0xd0
 77c:	f8cd a0ec 	str.w	sl, [sp, #236]	; 0xec
 780:	df00      	svc	0
 782:	e76d      	b.n	660 <iot_image::board::edge::common::run+0x118>
 784:	980a      	ldr	r0, [sp, #40]	; 0x28
 786:	b2c1      	uxtb	r1, r0
 788:	2902      	cmp	r1, #2
 78a:	d068      	beq.n	85e <iot_image::board::edge::common::run+0x316>
 78c:	9809      	ldr	r0, [sp, #36]	; 0x24
 78e:	07c0      	lsls	r0, r0, #31
 790:	d165      	bne.n	85e <iot_image::board::edge::common::run+0x316>
 792:	9808      	ldr	r0, [sp, #32]
 794:	4284      	cmp	r4, r0
 796:	bf08      	it	eq
 798:	4561      	cmpeq	r1, ip
 79a:	d160      	bne.n	85e <iot_image::board::edge::common::run+0x316>
 79c:	9a06      	ldr	r2, [sp, #24]
 79e:	7811      	ldrb	r1, [r2, #0]
 7a0:	7850      	ldrb	r0, [r2, #1]
 7a2:	2901      	cmp	r1, #1
 7a4:	f882 8000 	strb.w	r8, [r2]
 7a8:	d104      	bne.n	7b4 <iot_image::board::edge::common::run+0x26c>
 7aa:	9904      	ldr	r1, [sp, #16]
 7ac:	7809      	ldrb	r1, [r1, #0]
 7ae:	4288      	cmp	r0, r1
 7b0:	f000 8190 	beq.w	ad4 <iot_image::board::edge::common::run+0x58c>
 7b4:	f64f 7000 	movw	r0, #65280	; 0xff00
 7b8:	21ff      	movs	r1, #255	; 0xff
 7ba:	f2c0 00ff 	movt	r0, #255	; 0xff
 7be:	f2c0 7100 	movt	r1, #1792	; 0x700
 7c2:	4028      	ands	r0, r5
 7c4:	4408      	add	r0, r1
 7c6:	4659      	mov	r1, fp
 7c8:	f100 7080 	add.w	r0, r0, #16777216	; 0x1000000
 7cc:	9034      	str	r0, [sp, #208]	; 0xd0
 7ce:	f8cd 80d8 	str.w	r8, [sp, #216]	; 0xd8
 7d2:	9834      	ldr	r0, [sp, #208]	; 0xd0
 7d4:	903a      	str	r0, [sp, #232]	; 0xe8
 7d6:	2004      	movs	r0, #4
 7d8:	9035      	str	r0, [sp, #212]	; 0xd4
 7da:	a83a      	add	r0, sp, #232	; 0xe8
 7dc:	9034      	str	r0, [sp, #208]	; 0xd0
 7de:	2004      	movs	r0, #4
 7e0:	f8cd a0ec 	str.w	sl, [sp, #236]	; 0xec
 7e4:	df00      	svc	0
 7e6:	e73b      	b.n	660 <iot_image::board::edge::common::run+0x118>
 7e8:	980a      	ldr	r0, [sp, #40]	; 0x28
 7ea:	b2c0      	uxtb	r0, r0
 7ec:	2802      	cmp	r0, #2
 7ee:	d136      	bne.n	85e <iot_image::board::edge::common::run+0x316>
 7f0:	ab31      	add	r3, sp, #196	; 0xc4
 7f2:	2190      	movs	r1, #144	; 0x90
 7f4:	4648      	mov	r0, r9
 7f6:	b1c1      	cbz	r1, 82a <iot_image::board::edge::common::run+0x2e2>
 7f8:	f830 2b48 	ldrh.w	r2, [r0], #72
 7fc:	3948      	subs	r1, #72	; 0x48
 7fe:	42a2      	cmp	r2, r4
 800:	d1f9      	bne.n	7f6 <iot_image::board::edge::common::run+0x2ae>
 802:	f810 1c4a 	ldrb.w	r1, [r0, #-74]
 806:	2901      	cmp	r1, #1
 808:	d10f      	bne.n	82a <iot_image::board::edge::common::run+0x2e2>
 80a:	f810 9c49 	ldrb.w	r9, [r0, #-73]
 80e:	f1b9 0f7d 	cmp.w	r9, #125	; 0x7d
 812:	d80a      	bhi.n	82a <iot_image::board::edge::common::run+0x2e2>
 814:	2600      	movs	r6, #0
 816:	2104      	movs	r1, #4
 818:	f813 2016 	ldrb.w	r2, [r3, r6, lsl #1]
 81c:	2a01      	cmp	r2, #1
 81e:	f040 817d 	bne.w	b1c <iot_image::board::edge::common::run+0x5d4>
 822:	3902      	subs	r1, #2
 824:	f106 0601 	add.w	r6, r6, #1
 828:	d1f6      	bne.n	818 <iot_image::board::edge::common::run+0x2d0>
 82a:	f64f 7000 	movw	r0, #65280	; 0xff00
 82e:	21ff      	movs	r1, #255	; 0xff
 830:	f2c0 00ff 	movt	r0, #255	; 0xff
 834:	f2c0 7100 	movt	r1, #1792	; 0x700
 838:	4028      	ands	r0, r5
 83a:	4308      	orrs	r0, r1
 83c:	9034      	str	r0, [sp, #208]	; 0xd0
 83e:	f8cd 80d8 	str.w	r8, [sp, #216]	; 0xd8
 842:	4659      	mov	r1, fp
 844:	9834      	ldr	r0, [sp, #208]	; 0xd0
 846:	903a      	str	r0, [sp, #232]	; 0xe8
 848:	2004      	movs	r0, #4
 84a:	9035      	str	r0, [sp, #212]	; 0xd4
 84c:	a83a      	add	r0, sp, #232	; 0xe8
 84e:	9034      	str	r0, [sp, #208]	; 0xd0
 850:	2004      	movs	r0, #4
 852:	f8cd a0ec 	str.w	sl, [sp, #236]	; 0xec
 856:	df00      	svc	0
 858:	f8dd 901c 	ldr.w	r9, [sp, #28]
 85c:	e700      	b.n	660 <iot_image::board::edge::common::run+0x118>
 85e:	2c00      	cmp	r4, #0
 860:	f000 80bc 	beq.w	9dc <iot_image::board::edge::common::run+0x494>
 864:	2a01      	cmp	r2, #1
 866:	d142      	bne.n	8ee <iot_image::board::edge::common::run+0x3a6>
 868:	f8bd 10c0 	ldrh.w	r1, [sp, #192]	; 0xc0
 86c:	f64f 70ff 	movw	r0, #65535	; 0xffff
 870:	22ff      	movs	r2, #255	; 0xff
 872:	4281      	cmp	r1, r0
 874:	f000 80b3 	beq.w	9de <iot_image::board::edge::common::run+0x496>
 878:	3101      	adds	r1, #1
 87a:	42a1      	cmp	r1, r4
 87c:	bf08      	it	eq
 87e:	ebb8 6f55 	cmpeq.w	r8, r5, lsr #25
 882:	f040 80ac 	bne.w	9de <iot_image::board::edge::common::run+0x496>
 886:	eb0c 00cc 	add.w	r0, ip, ip, lsl #3
 88a:	a90c      	add	r1, sp, #48	; 0x30
 88c:	eb01 00c0 	add.w	r0, r1, r0, lsl #3
 890:	f8b0 1042 	ldrh.w	r1, [r0, #66]	; 0x42
 894:	2900      	cmp	r1, #0
 896:	f040 80a2 	bne.w	9de <iot_image::board::edge::common::run+0x496>
 89a:	f890 1032 	ldrb.w	r1, [r0, #50]	; 0x32
 89e:	2902      	cmp	r1, #2
 8a0:	bf04      	itt	eq
 8a2:	f890 103c 	ldrbeq.w	r1, [r0, #60]	; 0x3c
 8a6:	2900      	cmpeq	r1, #0
 8a8:	f040 8099 	bne.w	9de <iot_image::board::edge::common::run+0x496>
 8ac:	6b81      	ldr	r1, [r0, #56]	; 0x38
 8ae:	3101      	adds	r1, #1
 8b0:	f000 8095 	beq.w	9de <iot_image::board::edge::common::run+0x496>
 8b4:	6902      	ldr	r2, [r0, #16]
 8b6:	2601      	movs	r6, #1
 8b8:	6b43      	ldr	r3, [r0, #52]	; 0x34
 8ba:	2a00      	cmp	r2, #0
 8bc:	f880 603c 	strb.w	r6, [r0, #60]	; 0x3c
 8c0:	6381      	str	r1, [r0, #56]	; 0x38
 8c2:	f8c0 8010 	str.w	r8, [r0, #16]
 8c6:	f000 81c7 	beq.w	c58 <iot_image::board::edge::common::run+0x710>
 8ca:	f882 8000 	strb.w	r8, [r2]
 8ce:	e9c0 6100 	strd	r6, r1, [r0]
 8d2:	f880 8032 	strb.w	r8, [r0, #50]	; 0x32
 8d6:	8606      	strh	r6, [r0, #48]	; 0x30
 8d8:	e9c0 130a 	strd	r1, r3, [r0, #40]	; 0x28
 8dc:	f8a0 8044 	strh.w	r8, [r0, #68]	; 0x44
 8e0:	f8a0 4042 	strh.w	r4, [r0, #66]	; 0x42
 8e4:	e9c0 3202 	strd	r3, r2, [r0, #8]
 8e8:	f8ad 40c0 	strh.w	r4, [sp, #192]	; 0xc0
 8ec:	e0ef      	b.n	ace <iot_image::board::edge::common::run+0x586>
 8ee:	2390      	movs	r3, #144	; 0x90
 8f0:	4649      	mov	r1, r9
 8f2:	2b00      	cmp	r3, #0
 8f4:	d072      	beq.n	9dc <iot_image::board::edge::common::run+0x494>
 8f6:	460e      	mov	r6, r1
 8f8:	f101 0048 	add.w	r0, r1, #72	; 0x48
 8fc:	f836 1942 	ldrh.w	r1, [r6], #-66
 900:	3b48      	subs	r3, #72	; 0x48
 902:	42a1      	cmp	r1, r4
 904:	4601      	mov	r1, r0
 906:	d1f4      	bne.n	8f2 <iot_image::board::edge::common::run+0x3aa>
 908:	1e91      	subs	r1, r2, #2
 90a:	2904      	cmp	r1, #4
 90c:	d866      	bhi.n	9dc <iot_image::board::edge::common::run+0x494>
 90e:	e8df f001 	tbb	[pc, r1]
 912:	5f03      	.short	0x5f03
 914:	00153a23 	.word	0x00153a23
 918:	0e68      	lsrs	r0, r5, #25
 91a:	22ff      	movs	r2, #255	; 0xff
 91c:	283e      	cmp	r0, #62	; 0x3e
 91e:	d85e      	bhi.n	9de <iot_image::board::edge::common::run+0x496>
 920:	f896 0044 	ldrb.w	r0, [r6, #68]	; 0x44
 924:	07c0      	lsls	r0, r0, #31
 926:	bf04      	itt	eq
 928:	6830      	ldreq	r0, [r6, #0]
 92a:	2801      	cmpeq	r0, #1
 92c:	d157      	bne.n	9de <iot_image::board::edge::common::run+0x496>
 92e:	68f0      	ldr	r0, [r6, #12]
 930:	f880 c000 	strb.w	ip, [r0]
 934:	2001      	movs	r0, #1
 936:	f886 0044 	strb.w	r0, [r6, #68]	; 0x44
 93a:	e081      	b.n	a40 <iot_image::board::edge::common::run+0x4f8>
 93c:	f896 0032 	ldrb.w	r0, [r6, #50]	; 0x32
 940:	2802      	cmp	r0, #2
 942:	d04b      	beq.n	9dc <iot_image::board::edge::common::run+0x494>
 944:	f896 0030 	ldrb.w	r0, [r6, #48]	; 0x30
 948:	f886 8030 	strb.w	r8, [r6, #48]	; 0x30
 94c:	2801      	cmp	r0, #1
 94e:	d145      	bne.n	9dc <iot_image::board::edge::common::run+0x494>
 950:	6930      	ldr	r0, [r6, #16]
 952:	2800      	cmp	r0, #0
 954:	d16f      	bne.n	a36 <iot_image::board::edge::common::run+0x4ee>
 956:	e073      	b.n	a40 <iot_image::board::edge::common::run+0x4f8>
 958:	6830      	ldr	r0, [r6, #0]
 95a:	2802      	cmp	r0, #2
 95c:	d13e      	bne.n	9dc <iot_image::board::edge::common::run+0x494>
 95e:	f896 1032 	ldrb.w	r1, [r6, #50]	; 0x32
 962:	6870      	ldr	r0, [r6, #4]
 964:	2902      	cmp	r1, #2
 966:	f8c6 8000 	str.w	r8, [r6]
 96a:	d009      	beq.n	980 <iot_image::board::edge::common::run+0x438>
 96c:	6ab1      	ldr	r1, [r6, #40]	; 0x28
 96e:	4281      	cmp	r1, r0
 970:	d106      	bne.n	980 <iot_image::board::edge::common::run+0x438>
 972:	68b1      	ldr	r1, [r6, #8]
 974:	6af2      	ldr	r2, [r6, #44]	; 0x2c
 976:	428a      	cmp	r2, r1
 978:	bf04      	itt	eq
 97a:	6931      	ldreq	r1, [r6, #16]
 97c:	2900      	cmpeq	r1, #0
 97e:	d055      	beq.n	a2c <iot_image::board::edge::common::run+0x4e4>
 980:	2800      	cmp	r0, #0
 982:	d05d      	beq.n	a40 <iot_image::board::edge::common::run+0x4f8>
 984:	e152      	b.n	c2c <iot_image::board::edge::common::run+0x6e4>
 986:	f896 0044 	ldrb.w	r0, [r6, #68]	; 0x44
 98a:	b338      	cbz	r0, 9dc <iot_image::board::edge::common::run+0x494>
 98c:	f896 0045 	ldrb.w	r0, [r6, #69]	; 0x45
 990:	bb20      	cbnz	r0, 9dc <iot_image::board::edge::common::run+0x494>
 992:	f896 0032 	ldrb.w	r0, [r6, #50]	; 0x32
 996:	2802      	cmp	r0, #2
 998:	d020      	beq.n	9dc <iot_image::board::edge::common::run+0x494>
 99a:	6a70      	ldr	r0, [r6, #36]	; 0x24
 99c:	2801      	cmp	r0, #1
 99e:	f200 8142 	bhi.w	c26 <iot_image::board::edge::common::run+0x6de>
 9a2:	f106 0114 	add.w	r1, r6, #20
 9a6:	f851 2030 	ldr.w	r2, [r1, r0, lsl #3]
 9aa:	2a00      	cmp	r2, #0
 9ac:	bf18      	it	ne
 9ae:	f1c0 0001 	rsbne	r0, r0, #1
 9b2:	f851 2030 	ldr.w	r2, [r1, r0, lsl #3]
 9b6:	b98a      	cbnz	r2, 9dc <iot_image::board::edge::common::run+0x494>
 9b8:	eb01 00c0 	add.w	r0, r1, r0, lsl #3
 9bc:	e9d6 230a 	ldrd	r2, r3, [r6, #40]	; 0x28
 9c0:	e9c0 2300 	strd	r2, r3, [r0]
 9c4:	2001      	movs	r0, #1
 9c6:	f886 0031 	strb.w	r0, [r6, #49]	; 0x31
 9ca:	f886 0045 	strb.w	r0, [r6, #69]	; 0x45
 9ce:	e037      	b.n	a40 <iot_image::board::edge::common::run+0x4f8>
 9d0:	f896 0044 	ldrb.w	r0, [r6, #68]	; 0x44
 9d4:	b1d8      	cbz	r0, a0e <iot_image::board::edge::common::run+0x4c6>
 9d6:	6830      	ldr	r0, [r6, #0]
 9d8:	2801      	cmp	r0, #1
 9da:	d024      	beq.n	a26 <iot_image::board::edge::common::run+0x4de>
 9dc:	22ff      	movs	r2, #255	; 0xff
 9de:	f64f 7000 	movw	r0, #65280	; 0xff00
 9e2:	b2d1      	uxtb	r1, r2
 9e4:	f2c0 00ff 	movt	r0, #255	; 0xff
 9e8:	4028      	ands	r0, r5
 9ea:	ea40 6005 	orr.w	r0, r0, r5, lsl #24
 9ee:	4308      	orrs	r0, r1
 9f0:	9034      	str	r0, [sp, #208]	; 0xd0
 9f2:	f8cd 80d8 	str.w	r8, [sp, #216]	; 0xd8
 9f6:	4659      	mov	r1, fp
 9f8:	9834      	ldr	r0, [sp, #208]	; 0xd0
 9fa:	903a      	str	r0, [sp, #232]	; 0xe8
 9fc:	2004      	movs	r0, #4
 9fe:	9035      	str	r0, [sp, #212]	; 0xd4
 a00:	a83a      	add	r0, sp, #232	; 0xe8
 a02:	9034      	str	r0, [sp, #208]	; 0xd0
 a04:	2004      	movs	r0, #4
 a06:	f8cd a0ec 	str.w	sl, [sp, #236]	; 0xec
 a0a:	df00      	svc	0
 a0c:	e628      	b.n	660 <iot_image::board::edge::common::run+0x118>
 a0e:	f896 0032 	ldrb.w	r0, [r6, #50]	; 0x32
 a12:	22ff      	movs	r2, #255	; 0xff
 a14:	2802      	cmp	r0, #2
 a16:	d0e2      	beq.n	9de <iot_image::board::edge::common::run+0x496>
 a18:	f896 0030 	ldrb.w	r0, [r6, #48]	; 0x30
 a1c:	07c0      	lsls	r0, r0, #31
 a1e:	bf04      	itt	eq
 a20:	6830      	ldreq	r0, [r6, #0]
 a22:	2801      	cmpeq	r0, #1
 a24:	d1db      	bne.n	9de <iot_image::board::edge::common::run+0x496>
 a26:	2002      	movs	r0, #2
 a28:	6030      	str	r0, [r6, #0]
 a2a:	e009      	b.n	a40 <iot_image::board::edge::common::run+0x4f8>
 a2c:	68f0      	ldr	r0, [r6, #12]
 a2e:	6130      	str	r0, [r6, #16]
 a30:	f896 0030 	ldrb.w	r0, [r6, #48]	; 0x30
 a34:	b920      	cbnz	r0, a40 <iot_image::board::edge::common::run+0x4f8>
 a36:	2002      	movs	r0, #2
 a38:	f886 803c 	strb.w	r8, [r6, #60]	; 0x3c
 a3c:	f886 0032 	strb.w	r0, [r6, #50]	; 0x32
 a40:	6a70      	ldr	r0, [r6, #36]	; 0x24
 a42:	2801      	cmp	r0, #1
 a44:	f200 80ef 	bhi.w	c26 <iot_image::board::edge::common::run+0x6de>
 a48:	eb06 00c0 	add.w	r0, r6, r0, lsl #3
 a4c:	e9d0 2305 	ldrd	r2, r3, [r0, #20]
 a50:	f8c0 8014 	str.w	r8, [r0, #20]
 a54:	b1a2      	cbz	r2, a80 <iot_image::board::edge::common::run+0x538>
 a56:	6a70      	ldr	r0, [r6, #36]	; 0x24
 a58:	f1c0 0001 	rsb	r0, r0, #1
 a5c:	6270      	str	r0, [r6, #36]	; 0x24
 a5e:	f896 0032 	ldrb.w	r0, [r6, #50]	; 0x32
 a62:	2802      	cmp	r0, #2
 a64:	d02e      	beq.n	ac4 <iot_image::board::edge::common::run+0x57c>
 a66:	6af1      	ldr	r1, [r6, #44]	; 0x2c
 a68:	428b      	cmp	r3, r1
 a6a:	bf04      	itt	eq
 a6c:	6ab1      	ldreq	r1, [r6, #40]	; 0x28
 a6e:	428a      	cmpeq	r2, r1
 a70:	d10a      	bne.n	a88 <iot_image::board::edge::common::run+0x540>
 a72:	2001      	movs	r0, #1
 a74:	f886 0032 	strb.w	r0, [r6, #50]	; 0x32
 a78:	f896 0030 	ldrb.w	r0, [r6, #48]	; 0x30
 a7c:	b948      	cbnz	r0, a92 <iot_image::board::edge::common::run+0x54a>
 a7e:	e015      	b.n	aac <iot_image::board::edge::common::run+0x564>
 a80:	f896 0032 	ldrb.w	r0, [r6, #50]	; 0x32
 a84:	2802      	cmp	r0, #2
 a86:	d01d      	beq.n	ac4 <iot_image::board::edge::common::run+0x57c>
 a88:	f896 1030 	ldrb.w	r1, [r6, #48]	; 0x30
 a8c:	b171      	cbz	r1, aac <iot_image::board::edge::common::run+0x564>
 a8e:	07c0      	lsls	r0, r0, #31
 a90:	d01d      	beq.n	ace <iot_image::board::edge::common::run+0x586>
 a92:	6930      	ldr	r0, [r6, #16]
 a94:	b1d8      	cbz	r0, ace <iot_image::board::edge::common::run+0x586>
 a96:	2102      	movs	r1, #2
 a98:	f886 803c 	strb.w	r8, [r6, #60]	; 0x3c
 a9c:	f886 1032 	strb.w	r1, [r6, #50]	; 0x32
 aa0:	2101      	movs	r1, #1
 aa2:	7800      	ldrb	r0, [r0, #0]
 aa4:	f886 1040 	strb.w	r1, [r6, #64]	; 0x40
 aa8:	2141      	movs	r1, #65	; 0x41
 aaa:	e006      	b.n	aba <iot_image::board::edge::common::run+0x572>
 aac:	6930      	ldr	r0, [r6, #16]
 aae:	b170      	cbz	r0, ace <iot_image::board::edge::common::run+0x586>
 ab0:	2002      	movs	r0, #2
 ab2:	213c      	movs	r1, #60	; 0x3c
 ab4:	f886 0032 	strb.w	r0, [r6, #50]	; 0x32
 ab8:	2000      	movs	r0, #0
 aba:	5470      	strb	r0, [r6, r1]
 abc:	f896 0032 	ldrb.w	r0, [r6, #50]	; 0x32
 ac0:	2802      	cmp	r0, #2
 ac2:	d104      	bne.n	ace <iot_image::board::edge::common::run+0x586>
 ac4:	f896 0040 	ldrb.w	r0, [r6, #64]	; 0x40
 ac8:	b908      	cbnz	r0, ace <iot_image::board::edge::common::run+0x586>
 aca:	f8a6 8042 	strh.w	r8, [r6, #66]	; 0x42
 ace:	f045 0280 	orr.w	r2, r5, #128	; 0x80
 ad2:	e784      	b.n	9de <iot_image::board::edge::common::run+0x496>
 ad4:	9801      	ldr	r0, [sp, #4]
 ad6:	f64f 7100 	movw	r1, #65280	; 0xff00
 ada:	9c0a      	ldr	r4, [sp, #40]	; 0x28
 adc:	f2c0 01ff 	movt	r1, #255	; 0xff
 ae0:	4029      	ands	r1, r5
 ae2:	4060      	eors	r0, r4
 ae4:	07c0      	lsls	r0, r0, #31
 ae6:	4620      	mov	r0, r4
 ae8:	bf18      	it	ne
 aea:	f040 0002 	orrne.w	r0, r0, #2
 aee:	ea41 6000 	orr.w	r0, r1, r0, lsl #24
 af2:	4659      	mov	r1, fp
 af4:	f040 002e 	orr.w	r0, r0, #46	; 0x2e
 af8:	9034      	str	r0, [sp, #208]	; 0xd0
 afa:	f8cd 80d8 	str.w	r8, [sp, #216]	; 0xd8
 afe:	9834      	ldr	r0, [sp, #208]	; 0xd0
 b00:	903a      	str	r0, [sp, #232]	; 0xe8
 b02:	2004      	movs	r0, #4
 b04:	9035      	str	r0, [sp, #212]	; 0xd4
 b06:	a83a      	add	r0, sp, #232	; 0xe8
 b08:	9034      	str	r0, [sp, #208]	; 0xd0
 b0a:	2004      	movs	r0, #4
 b0c:	f8cd a0ec 	str.w	sl, [sp, #236]	; 0xec
 b10:	df00      	svc	0
 b12:	9401      	str	r4, [sp, #4]
 b14:	2002      	movs	r0, #2
 b16:	9b09      	ldr	r3, [sp, #36]	; 0x24
 b18:	900a      	str	r0, [sp, #40]	; 0x28
 b1a:	e5a0      	b.n	65e <iot_image::board::edge::common::run+0x116>
 b1c:	2101      	movs	r1, #1
 b1e:	aa32      	add	r2, sp, #200	; 0xc8
 b20:	f803 1016 	strb.w	r1, [r3, r6, lsl #1]
 b24:	f1b9 0f4f 	cmp.w	r9, #79	; 0x4f
 b28:	9903      	ldr	r1, [sp, #12]
 b2a:	f820 8c48 	strh.w	r8, [r0, #-72]
 b2e:	f800 8c4a 	strb.w	r8, [r0, #-74]
 b32:	eb03 0046 	add.w	r0, r3, r6, lsl #1
 b36:	f812 c001 	ldrb.w	ip, [r2, r1]
 b3a:	f880 9001 	strb.w	r9, [r0, #1]
 b3e:	9805      	ldr	r0, [sp, #20]
 b40:	f802 9001 	strb.w	r9, [r2, r1]
 b44:	eba0 000c 	sub.w	r0, r0, ip
 b48:	4448      	add	r0, r9
 b4a:	9005      	str	r0, [sp, #20]
 b4c:	f8ad 00cc 	strh.w	r0, [sp, #204]	; 0xcc
 b50:	f04f 0000 	mov.w	r0, #0
 b54:	bf88      	it	hi
 b56:	2001      	movhi	r0, #1
 b58:	9009      	str	r0, [sp, #36]	; 0x24
 b5a:	1c48      	adds	r0, r1, #1
 b5c:	f1b9 0f4f 	cmp.w	r9, #79	; 0x4f
 b60:	f000 0003 	and.w	r0, r0, #3
 b64:	9003      	str	r0, [sp, #12]
 b66:	d930      	bls.n	bca <iot_image::board::edge::common::run+0x682>
 b68:	f64f 7000 	movw	r0, #65280	; 0xff00
 b6c:	e9cd 8835 	strd	r8, r8, [sp, #212]	; 0xd4
 b70:	f2c0 00ff 	movt	r0, #255	; 0xff
 b74:	4005      	ands	r5, r0
 b76:	f045 0009 	orr.w	r0, r5, #9
 b7a:	9034      	str	r0, [sp, #208]	; 0xd0
 b7c:	f8cd a0ec 	str.w	sl, [sp, #236]	; 0xec
 b80:	4659      	mov	r1, fp
 b82:	2001      	movs	r0, #1
 b84:	df00      	svc	0
 b86:	900a      	str	r0, [sp, #40]	; 0x28
 b88:	ea45 6009 	orr.w	r0, r5, r9, lsl #24
 b8c:	f04f 0904 	mov.w	r9, #4
 b90:	f040 0029 	orr.w	r0, r0, #41	; 0x29
 b94:	9034      	str	r0, [sp, #208]	; 0xd0
 b96:	f8cd 80d8 	str.w	r8, [sp, #216]	; 0xd8
 b9a:	ad3a      	add	r5, sp, #232	; 0xe8
 b9c:	9834      	ldr	r0, [sp, #208]	; 0xd0
 b9e:	4659      	mov	r1, fp
 ba0:	903a      	str	r0, [sp, #232]	; 0xe8
 ba2:	2004      	movs	r0, #4
 ba4:	f8cd 90d4 	str.w	r9, [sp, #212]	; 0xd4
 ba8:	9534      	str	r5, [sp, #208]	; 0xd0
 baa:	f8cd a0ec 	str.w	sl, [sp, #236]	; 0xec
 bae:	df00      	svc	0
 bb0:	980a      	ldr	r0, [sp, #40]	; 0x28
 bb2:	4659      	mov	r1, fp
 bb4:	9034      	str	r0, [sp, #208]	; 0xd0
 bb6:	f8cd 80d8 	str.w	r8, [sp, #216]	; 0xd8
 bba:	9834      	ldr	r0, [sp, #208]	; 0xd0
 bbc:	e9cd 0a3a 	strd	r0, sl, [sp, #232]	; 0xe8
 bc0:	2004      	movs	r0, #4
 bc2:	e9cd 5934 	strd	r5, r9, [sp, #208]	; 0xd0
 bc6:	df00      	svc	0
 bc8:	e025      	b.n	c16 <iot_image::board::edge::common::run+0x6ce>
 bca:	f64f 7000 	movw	r0, #65280	; 0xff00
 bce:	4659      	mov	r1, fp
 bd0:	f2c0 00ff 	movt	r0, #255	; 0xff
 bd4:	4005      	ands	r5, r0
 bd6:	ea45 6009 	orr.w	r0, r5, r9, lsl #24
 bda:	f10d 09e8 	add.w	r9, sp, #232	; 0xe8
 bde:	f040 0029 	orr.w	r0, r0, #41	; 0x29
 be2:	9034      	str	r0, [sp, #208]	; 0xd0
 be4:	f8cd 80d8 	str.w	r8, [sp, #216]	; 0xd8
 be8:	9834      	ldr	r0, [sp, #208]	; 0xd0
 bea:	903a      	str	r0, [sp, #232]	; 0xe8
 bec:	2004      	movs	r0, #4
 bee:	9035      	str	r0, [sp, #212]	; 0xd4
 bf0:	f8cd 90d0 	str.w	r9, [sp, #208]	; 0xd0
 bf4:	f8cd a0ec 	str.w	sl, [sp, #236]	; 0xec
 bf8:	df00      	svc	0
 bfa:	f045 002a 	orr.w	r0, r5, #42	; 0x2a
 bfe:	9034      	str	r0, [sp, #208]	; 0xd0
 c00:	f8cd 80d8 	str.w	r8, [sp, #216]	; 0xd8
 c04:	4659      	mov	r1, fp
 c06:	9834      	ldr	r0, [sp, #208]	; 0xd0
 c08:	903a      	str	r0, [sp, #232]	; 0xe8
 c0a:	2004      	movs	r0, #4
 c0c:	e9cd 9034 	strd	r9, r0, [sp, #208]	; 0xd0
 c10:	f8cd a0ec 	str.w	sl, [sp, #236]	; 0xec
 c14:	df00      	svc	0
 c16:	9b09      	ldr	r3, [sp, #36]	; 0x24
 c18:	a831      	add	r0, sp, #196	; 0xc4
 c1a:	930a      	str	r3, [sp, #40]	; 0x28
 c1c:	a932      	add	r1, sp, #200	; 0xc8
 c1e:	9408      	str	r4, [sp, #32]
 c20:	f8dd 901c 	ldr.w	r9, [sp, #28]
 c24:	e50d      	b.n	642 <iot_image::board::edge::common::run+0xfa>
 c26:	2102      	movs	r1, #2
 c28:	f000 f83e 	bl	ca8 <core::panicking::panic_bounds_check>
 c2c:	f640 50ae 	movw	r0, #3502	; 0xdae
 c30:	2109      	movs	r1, #9
 c32:	f2c0 0000 	movt	r0, #0
 c36:	f000 f84c 	bl	cd2 <core::option::expect_failed>
 c3a:	2000      	movs	r0, #0
 c3c:	f1a7 0122 	sub.w	r1, r7, #34	; 0x22
 c40:	9034      	str	r0, [sp, #208]	; 0xd0
 c42:	a833      	add	r0, sp, #204	; 0xcc
 c44:	aa34      	add	r2, sp, #208	; 0xd0
 c46:	f7ff fa4b 	bl	e0 <core::panicking::assert_failed>
 c4a:	f640 600f 	movw	r0, #3599	; 0xe0f
 c4e:	211e      	movs	r1, #30
 c50:	f2c0 0000 	movt	r0, #0
 c54:	f000 f83d 	bl	cd2 <core::option::expect_failed>
 c58:	f640 50b7 	movw	r0, #3511	; 0xdb7
 c5c:	211e      	movs	r1, #30
 c5e:	f2c0 0000 	movt	r0, #0
 c62:	f000 f836 	bl	cd2 <core::option::expect_failed>
 c66:	f000 f82b 	bl	cc0 <core::option::unwrap_failed>
