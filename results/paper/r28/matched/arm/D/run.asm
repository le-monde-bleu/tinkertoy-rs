 548:	b580      	push	{r7, lr}
 54a:	466f      	mov	r7, sp
 54c:	b09c      	sub	sp, #112	; 0x70
 54e:	f04f 0b00 	mov.w	fp, #0
 552:	f44f 3000 	mov.w	r0, #131072	; 0x20000
 556:	e9cd b00c 	strd	fp, r0, [sp, #48]	; 0x30
 55a:	f64f 7800 	movw	r8, #65280	; 0xff00
 55e:	e9cd b00a 	strd	fp, r0, [sp, #40]	; 0x28
 562:	f1a7 004a 	sub.w	r0, r7, #74	; 0x4a
 566:	900e      	str	r0, [sp, #56]	; 0x38
 568:	2000      	movs	r0, #0
 56a:	9004      	str	r0, [sp, #16]
 56c:	2002      	movs	r0, #2
 56e:	ae1b      	add	r6, sp, #108	; 0x6c
 570:	f10d 0a28 	add.w	sl, sp, #40	; 0x28
 574:	a912      	add	r1, sp, #72	; 0x48
 576:	9008      	str	r0, [sp, #32]
 578:	2000      	movs	r0, #0
 57a:	f2c0 08ff 	movt	r8, #255	; 0xff
 57e:	f827 bc4a 	strh.w	fp, [r7, #-74]
 582:	f8ad b03c 	strh.w	fp, [sp, #60]	; 0x3c
 586:	e9cd bb11 	strd	fp, fp, [sp, #68]	; 0x44
 58a:	f8ad b04c 	strh.w	fp, [sp, #76]	; 0x4c
 58e:	9006      	str	r0, [sp, #24]
 590:	9003      	str	r0, [sp, #12]
 592:	9000      	str	r0, [sp, #0]
 594:	a811      	add	r0, sp, #68	; 0x44
 596:	eb00 0049 	add.w	r0, r0, r9, lsl #1
 59a:	9005      	str	r0, [sp, #20]
 59c:	9804      	ldr	r0, [sp, #16]
 59e:	f10d 0950 	add.w	r9, sp, #80	; 0x50
 5a2:	f020 0003 	bic.w	r0, r0, #3
 5a6:	0580      	lsls	r0, r0, #22
 5a8:	9001      	str	r0, [sp, #4]
 5aa:	9803      	ldr	r0, [sp, #12]
 5ac:	3801      	subs	r0, #1
 5ae:	f000 0003 	and.w	r0, r0, #3
 5b2:	4408      	add	r0, r1
 5b4:	9002      	str	r0, [sp, #8]
 5b6:	9207      	str	r2, [sp, #28]
 5b8:	f8cd b058 	str.w	fp, [sp, #88]	; 0x58
 5bc:	4631      	mov	r1, r6
 5be:	e9cd bb14 	strd	fp, fp, [sp, #80]	; 0x50
 5c2:	2003      	movs	r0, #3
 5c4:	f8cd 906c 	str.w	r9, [sp, #108]	; 0x6c
 5c8:	df00      	svc	0
 5ca:	2800      	cmp	r0, #0
 5cc:	d0f4      	beq.n	5b8 <iot_image::board::edge::common::run+0x70>
 5ce:	4605      	mov	r5, r0
 5d0:	f44f 407f 	mov.w	r0, #65280	; 0xff00
 5d4:	ea00 2015 	and.w	r0, r0, r5, lsr #8
 5d8:	b2a9      	uxth	r1, r5
 5da:	ea40 2411 	orr.w	r4, r0, r1, lsr #8
 5de:	b2ea      	uxtb	r2, r5
 5e0:	0e28      	lsrs	r0, r5, #24
 5e2:	2a07      	cmp	r2, #7
 5e4:	f000 80a7 	beq.w	736 <iot_image::board::edge::common::run+0x1ee>
 5e8:	2a08      	cmp	r2, #8
 5ea:	f000 8075 	beq.w	6d8 <iot_image::board::edge::common::run+0x190>
 5ee:	2a09      	cmp	r2, #9
 5f0:	bf08      	it	eq
 5f2:	ebbb 6f15 	cmpeq.w	fp, r5, lsr #24
 5f6:	f040 80b3 	bne.w	760 <iot_image::board::edge::common::run+0x218>
 5fa:	9908      	ldr	r1, [sp, #32]
 5fc:	b2c9      	uxtb	r1, r1
 5fe:	2902      	cmp	r1, #2
 600:	bf1c      	itt	ne
 602:	9907      	ldrne	r1, [sp, #28]
 604:	f011 0101 	andsne.w	r1, r1, #1
 608:	f000 80aa 	beq.w	760 <iot_image::board::edge::common::run+0x218>
 60c:	9906      	ldr	r1, [sp, #24]
 60e:	428c      	cmp	r4, r1
 610:	f040 80a6 	bne.w	760 <iot_image::board::edge::common::run+0x218>
 614:	ab12      	add	r3, sp, #72	; 0x48
 616:	2000      	movs	r0, #0
 618:	2100      	movs	r1, #0
 61a:	5c5a      	ldrb	r2, [r3, r1]
 61c:	3101      	adds	r1, #1
 61e:	2904      	cmp	r1, #4
 620:	4410      	add	r0, r2
 622:	d1fa      	bne.n	61a <iot_image::board::edge::common::run+0xd2>
 624:	9904      	ldr	r1, [sp, #16]
 626:	f827 0c22 	strh.w	r0, [r7, #-34]
 62a:	b280      	uxth	r0, r0
 62c:	b289      	uxth	r1, r1
 62e:	4281      	cmp	r1, r0
 630:	f040 8216 	bne.w	a60 <iot_image::board::edge::common::run+0x518>
 634:	f8cd b058 	str.w	fp, [sp, #88]	; 0x58
 638:	4631      	mov	r1, r6
 63a:	e9cd bb14 	strd	fp, fp, [sp, #80]	; 0x50
 63e:	200a      	movs	r0, #10
 640:	f8cd 906c 	str.w	r9, [sp, #108]	; 0x6c
 644:	df00      	svc	0
 646:	2800      	cmp	r0, #0
 648:	f000 8212 	beq.w	a70 <iot_image::board::edge::common::run+0x528>
 64c:	4604      	mov	r4, r0
 64e:	ea05 0008 	and.w	r0, r5, r8
 652:	9007      	str	r0, [sp, #28]
 654:	f040 002d 	orr.w	r0, r0, #45	; 0x2d
 658:	9014      	str	r0, [sp, #80]	; 0x50
 65a:	2500      	movs	r5, #0
 65c:	9516      	str	r5, [sp, #88]	; 0x58
 65e:	4631      	mov	r1, r6
 660:	9814      	ldr	r0, [sp, #80]	; 0x50
 662:	901a      	str	r0, [sp, #104]	; 0x68
 664:	2004      	movs	r0, #4
 666:	9015      	str	r0, [sp, #84]	; 0x54
 668:	a81a      	add	r0, sp, #104	; 0x68
 66a:	9014      	str	r0, [sp, #80]	; 0x50
 66c:	2004      	movs	r0, #4
 66e:	f8cd 906c 	str.w	r9, [sp, #108]	; 0x6c
 672:	df00      	svc	0
 674:	9414      	str	r4, [sp, #80]	; 0x50
 676:	ac1a      	add	r4, sp, #104	; 0x68
 678:	9516      	str	r5, [sp, #88]	; 0x58
 67a:	4631      	mov	r1, r6
 67c:	9814      	ldr	r0, [sp, #80]	; 0x50
 67e:	901a      	str	r0, [sp, #104]	; 0x68
 680:	2004      	movs	r0, #4
 682:	9015      	str	r0, [sp, #84]	; 0x54
 684:	9414      	str	r4, [sp, #80]	; 0x50
 686:	f8cd 906c 	str.w	r9, [sp, #108]	; 0x6c
 68a:	df00      	svc	0
 68c:	9516      	str	r5, [sp, #88]	; 0x58
 68e:	e9cd 5514 	strd	r5, r5, [sp, #80]	; 0x50
 692:	4631      	mov	r1, r6
 694:	f8cd 906c 	str.w	r9, [sp, #108]	; 0x6c
 698:	2007      	movs	r0, #7
 69a:	df00      	svc	0
 69c:	9014      	str	r0, [sp, #80]	; 0x50
 69e:	9516      	str	r5, [sp, #88]	; 0x58
 6a0:	4631      	mov	r1, r6
 6a2:	9814      	ldr	r0, [sp, #80]	; 0x50
 6a4:	901a      	str	r0, [sp, #104]	; 0x68
 6a6:	2004      	movs	r0, #4
 6a8:	e9cd 4014 	strd	r4, r0, [sp, #80]	; 0x50
 6ac:	f8cd 906c 	str.w	r9, [sp, #108]	; 0x6c
 6b0:	df00      	svc	0
 6b2:	9801      	ldr	r0, [sp, #4]
 6b4:	9907      	ldr	r1, [sp, #28]
 6b6:	4308      	orrs	r0, r1
 6b8:	4631      	mov	r1, r6
 6ba:	f040 002c 	orr.w	r0, r0, #44	; 0x2c
 6be:	9014      	str	r0, [sp, #80]	; 0x50
 6c0:	9516      	str	r5, [sp, #88]	; 0x58
 6c2:	9814      	ldr	r0, [sp, #80]	; 0x50
 6c4:	901a      	str	r0, [sp, #104]	; 0x68
 6c6:	2000      	movs	r0, #0
 6c8:	9007      	str	r0, [sp, #28]
 6ca:	2004      	movs	r0, #4
 6cc:	e9cd 4014 	strd	r4, r0, [sp, #80]	; 0x50
 6d0:	f8cd 906c 	str.w	r9, [sp, #108]	; 0x6c
 6d4:	df00      	svc	0
 6d6:	e76f      	b.n	5b8 <iot_image::board::edge::common::run+0x70>
 6d8:	9908      	ldr	r1, [sp, #32]
 6da:	b2c9      	uxtb	r1, r1
 6dc:	2902      	cmp	r1, #2
 6de:	d03f      	beq.n	760 <iot_image::board::edge::common::run+0x218>
 6e0:	9b07      	ldr	r3, [sp, #28]
 6e2:	07db      	lsls	r3, r3, #31
 6e4:	d13c      	bne.n	760 <iot_image::board::edge::common::run+0x218>
 6e6:	9b06      	ldr	r3, [sp, #24]
 6e8:	429c      	cmp	r4, r3
 6ea:	bf08      	it	eq
 6ec:	4281      	cmpeq	r1, r0
 6ee:	d137      	bne.n	760 <iot_image::board::edge::common::run+0x218>
 6f0:	9a05      	ldr	r2, [sp, #20]
 6f2:	7811      	ldrb	r1, [r2, #0]
 6f4:	7850      	ldrb	r0, [r2, #1]
 6f6:	2901      	cmp	r1, #1
 6f8:	f882 b000 	strb.w	fp, [r2]
 6fc:	d104      	bne.n	708 <iot_image::board::edge::common::run+0x1c0>
 6fe:	9902      	ldr	r1, [sp, #8]
 700:	7809      	ldrb	r1, [r1, #0]
 702:	4288      	cmp	r0, r1
 704:	f000 8107 	beq.w	916 <iot_image::board::edge::common::run+0x3ce>
 708:	21ff      	movs	r1, #255	; 0xff
 70a:	ea05 0008 	and.w	r0, r5, r8
 70e:	f2c0 7100 	movt	r1, #1792	; 0x700
 712:	4408      	add	r0, r1
 714:	f100 7080 	add.w	r0, r0, #16777216	; 0x1000000
 718:	9014      	str	r0, [sp, #80]	; 0x50
 71a:	f8cd b058 	str.w	fp, [sp, #88]	; 0x58
 71e:	4631      	mov	r1, r6
 720:	9814      	ldr	r0, [sp, #80]	; 0x50
 722:	901a      	str	r0, [sp, #104]	; 0x68
 724:	2004      	movs	r0, #4
 726:	9015      	str	r0, [sp, #84]	; 0x54
 728:	a81a      	add	r0, sp, #104	; 0x68
 72a:	9014      	str	r0, [sp, #80]	; 0x50
 72c:	2004      	movs	r0, #4
 72e:	f8cd 906c 	str.w	r9, [sp, #108]	; 0x6c
 732:	df00      	svc	0
 734:	e740      	b.n	5b8 <iot_image::board::edge::common::run+0x70>
 736:	9908      	ldr	r1, [sp, #32]
 738:	b2c9      	uxtb	r1, r1
 73a:	2902      	cmp	r1, #2
 73c:	d110      	bne.n	760 <iot_image::board::edge::common::run+0x218>
 73e:	4646      	mov	r6, r8
 740:	2000      	movs	r0, #0
 742:	2210      	movs	r2, #16
 744:	f83a 1030 	ldrh.w	r1, [sl, r0, lsl #3]
 748:	42a1      	cmp	r1, r4
 74a:	d104      	bne.n	756 <iot_image::board::edge::common::run+0x20e>
 74c:	eb0a 01c0 	add.w	r1, sl, r0, lsl #3
 750:	798b      	ldrb	r3, [r1, #6]
 752:	2b04      	cmp	r3, #4
 754:	d067      	beq.n	826 <iot_image::board::edge::common::run+0x2de>
 756:	3a08      	subs	r2, #8
 758:	f100 0001 	add.w	r0, r0, #1
 75c:	d1f2      	bne.n	744 <iot_image::board::edge::common::run+0x1fc>
 75e:	e075      	b.n	84c <iot_image::board::edge::common::run+0x304>
 760:	2c00      	cmp	r4, #0
 762:	f000 80a8 	beq.w	8b6 <iot_image::board::edge::common::run+0x36e>
 766:	2a01      	cmp	r2, #1
 768:	d120      	bne.n	7ac <iot_image::board::edge::common::run+0x264>
 76a:	ebbb 6f55 	cmp.w	fp, r5, lsr #25
 76e:	f040 80a2 	bne.w	8b6 <iot_image::board::edge::common::run+0x36e>
 772:	eb0a 00c0 	add.w	r0, sl, r0, lsl #3
 776:	7981      	ldrb	r1, [r0, #6]
 778:	2902      	cmp	r1, #2
 77a:	f040 809c 	bne.w	8b6 <iot_image::board::edge::common::run+0x36e>
 77e:	f8bd 103c 	ldrh.w	r1, [sp, #60]	; 0x3c
 782:	f64f 73ff 	movw	r3, #65535	; 0xffff
 786:	22ff      	movs	r2, #255	; 0xff
 788:	4299      	cmp	r1, r3
 78a:	f000 8095 	beq.w	8b8 <iot_image::board::edge::common::run+0x370>
 78e:	3101      	adds	r1, #1
 790:	42a1      	cmp	r1, r4
 792:	f040 8091 	bne.w	8b8 <iot_image::board::edge::common::run+0x370>
 796:	1c81      	adds	r1, r0, #2
 798:	f8ad 403c 	strh.w	r4, [sp, #60]	; 0x3c
 79c:	8004      	strh	r4, [r0, #0]
 79e:	f8c1 b000 	str.w	fp, [r1]
 7a2:	f881 b004 	strb.w	fp, [r1, #4]
 7a6:	f045 0280 	orr.w	r2, r5, #128	; 0x80
 7aa:	e085      	b.n	8b8 <iot_image::board::edge::common::run+0x370>
 7ac:	2300      	movs	r3, #0
 7ae:	2110      	movs	r1, #16
 7b0:	f83a 6033 	ldrh.w	r6, [sl, r3, lsl #3]
 7b4:	42a6      	cmp	r6, r4
 7b6:	d004      	beq.n	7c2 <iot_image::board::edge::common::run+0x27a>
 7b8:	3908      	subs	r1, #8
 7ba:	f103 0301 	add.w	r3, r3, #1
 7be:	d1f7      	bne.n	7b0 <iot_image::board::edge::common::run+0x268>
 7c0:	e00a      	b.n	7d8 <iot_image::board::edge::common::run+0x290>
 7c2:	eb0a 01c3 	add.w	r1, sl, r3, lsl #3
 7c6:	f891 e006 	ldrb.w	lr, [r1, #6]
 7ca:	f1ae 0402 	sub.w	r4, lr, #2
 7ce:	b2e6      	uxtb	r6, r4
 7d0:	2e02      	cmp	r6, #2
 7d2:	d804      	bhi.n	7de <iot_image::board::edge::common::run+0x296>
 7d4:	2c01      	cmp	r4, #1
 7d6:	d002      	beq.n	7de <iot_image::board::edge::common::run+0x296>
 7d8:	22ff      	movs	r2, #255	; 0xff
 7da:	ae1b      	add	r6, sp, #108	; 0x6c
 7dc:	e06c      	b.n	8b8 <iot_image::board::edge::common::run+0x370>
 7de:	3a02      	subs	r2, #2
 7e0:	ae1b      	add	r6, sp, #108	; 0x6c
 7e2:	2a04      	cmp	r2, #4
 7e4:	d867      	bhi.n	8b6 <iot_image::board::edge::common::run+0x36e>
 7e6:	f20f 040c 	addw	r4, pc, #12
 7ea:	f101 0c02 	add.w	ip, r1, #2
 7ee:	eb04 0482 	add.w	r4, r4, r2, lsl #2
 7f2:	46a7      	mov	pc, r4
 7f4:	f000 b808 	b.w	808 <iot_image::board::edge::common::run+0x2c0>
 7f8:	f000 b859 	b.w	8ae <iot_image::board::edge::common::run+0x366>
 7fc:	f000 b849 	b.w	892 <iot_image::board::edge::common::run+0x34a>
 800:	f000 b84d 	b.w	89e <iot_image::board::edge::common::run+0x356>
 804:	f000 b83b 	b.w	87e <iot_image::board::edge::common::run+0x336>
 808:	f89c 2000 	ldrb.w	r2, [ip]
 80c:	2a00      	cmp	r2, #0
 80e:	d152      	bne.n	8b6 <iot_image::board::edge::common::run+0x36e>
 810:	0e6c      	lsrs	r4, r5, #25
 812:	22ff      	movs	r2, #255	; 0xff
 814:	2c3e      	cmp	r4, #62	; 0x3e
 816:	d84f      	bhi.n	8b8 <iot_image::board::edge::common::run+0x370>
 818:	78cc      	ldrb	r4, [r1, #3]
 81a:	07e4      	lsls	r4, r4, #31
 81c:	d14c      	bne.n	8b8 <iot_image::board::edge::common::run+0x370>
 81e:	9a0e      	ldr	r2, [sp, #56]	; 0x38
 820:	54d0      	strb	r0, [r2, r3]
 822:	4660      	mov	r0, ip
 824:	e063      	b.n	8ee <iot_image::board::edge::common::run+0x3a6>
 826:	9a0e      	ldr	r2, [sp, #56]	; 0x38
 828:	f812 8000 	ldrb.w	r8, [r2, r0]
 82c:	f1b8 0f7d 	cmp.w	r8, #125	; 0x7d
 830:	d80c      	bhi.n	84c <iot_image::board::edge::common::run+0x304>
 832:	f04f 0900 	mov.w	r9, #0
 836:	2204      	movs	r2, #4
 838:	ab11      	add	r3, sp, #68	; 0x44
 83a:	f813 3019 	ldrb.w	r3, [r3, r9, lsl #1]
 83e:	2b01      	cmp	r3, #1
 840:	f040 808a 	bne.w	958 <iot_image::board::edge::common::run+0x410>
 844:	3a02      	subs	r2, #2
 846:	f109 0901 	add.w	r9, r9, #1
 84a:	d1f5      	bne.n	838 <iot_image::board::edge::common::run+0x2f0>
 84c:	21ff      	movs	r1, #255	; 0xff
 84e:	ea05 0006 	and.w	r0, r5, r6
 852:	f2c0 7100 	movt	r1, #1792	; 0x700
 856:	4308      	orrs	r0, r1
 858:	9014      	str	r0, [sp, #80]	; 0x50
 85a:	f10d 0950 	add.w	r9, sp, #80	; 0x50
 85e:	46b0      	mov	r8, r6
 860:	ae1b      	add	r6, sp, #108	; 0x6c
 862:	9814      	ldr	r0, [sp, #80]	; 0x50
 864:	901a      	str	r0, [sp, #104]	; 0x68
 866:	2004      	movs	r0, #4
 868:	9015      	str	r0, [sp, #84]	; 0x54
 86a:	a81a      	add	r0, sp, #104	; 0x68
 86c:	9014      	str	r0, [sp, #80]	; 0x50
 86e:	4631      	mov	r1, r6
 870:	f8cd b058 	str.w	fp, [sp, #88]	; 0x58
 874:	2004      	movs	r0, #4
 876:	f8cd 906c 	str.w	r9, [sp, #108]	; 0x6c
 87a:	df00      	svc	0
 87c:	e69c      	b.n	5b8 <iot_image::board::edge::common::run+0x70>
 87e:	ea5f 70ce 	movs.w	r0, lr, lsl #31
 882:	d118      	bne.n	8b6 <iot_image::board::edge::common::run+0x36e>
 884:	2001      	movs	r0, #1
 886:	7188      	strb	r0, [r1, #6]
 888:	7908      	ldrb	r0, [r1, #4]
 88a:	2800      	cmp	r0, #0
 88c:	f43f af8b 	beq.w	7a6 <iot_image::board::edge::common::run+0x25e>
 890:	e036      	b.n	900 <iot_image::board::edge::common::run+0x3b8>
 892:	78c8      	ldrb	r0, [r1, #3]
 894:	b178      	cbz	r0, 8b6 <iot_image::board::edge::common::run+0x36e>
 896:	4608      	mov	r0, r1
 898:	f810 2f04 	ldrb.w	r2, [r0, #4]!
 89c:	e005      	b.n	8aa <iot_image::board::edge::common::run+0x362>
 89e:	f89c 0000 	ldrb.w	r0, [ip]
 8a2:	b140      	cbz	r0, 8b6 <iot_image::board::edge::common::run+0x36e>
 8a4:	4608      	mov	r0, r1
 8a6:	f810 2f05 	ldrb.w	r2, [r0, #5]!
 8aa:	b922      	cbnz	r2, 8b6 <iot_image::board::edge::common::run+0x36e>
 8ac:	e01f      	b.n	8ee <iot_image::board::edge::common::run+0x3a6>
 8ae:	4608      	mov	r0, r1
 8b0:	f810 2f03 	ldrb.w	r2, [r0, #3]!
 8b4:	b1aa      	cbz	r2, 8e2 <iot_image::board::edge::common::run+0x39a>
 8b6:	22ff      	movs	r2, #255	; 0xff
 8b8:	ea05 0008 	and.w	r0, r5, r8
 8bc:	b2d1      	uxtb	r1, r2
 8be:	ea40 6005 	orr.w	r0, r0, r5, lsl #24
 8c2:	4308      	orrs	r0, r1
 8c4:	9014      	str	r0, [sp, #80]	; 0x50
 8c6:	f8cd b058 	str.w	fp, [sp, #88]	; 0x58
 8ca:	4631      	mov	r1, r6
 8cc:	9814      	ldr	r0, [sp, #80]	; 0x50
 8ce:	901a      	str	r0, [sp, #104]	; 0x68
 8d0:	2004      	movs	r0, #4
 8d2:	9015      	str	r0, [sp, #84]	; 0x54
 8d4:	a81a      	add	r0, sp, #104	; 0x68
 8d6:	9014      	str	r0, [sp, #80]	; 0x50
 8d8:	2004      	movs	r0, #4
 8da:	f8cd 906c 	str.w	r9, [sp, #108]	; 0x6c
 8de:	df00      	svc	0
 8e0:	e66a      	b.n	5b8 <iot_image::board::edge::common::run+0x70>
 8e2:	f89c 2000 	ldrb.w	r2, [ip]
 8e6:	b912      	cbnz	r2, 8ee <iot_image::board::edge::common::run+0x3a6>
 8e8:	ea5f 72ce 	movs.w	r2, lr, lsl #31
 8ec:	d0e3      	beq.n	8b6 <iot_image::board::edge::common::run+0x36e>
 8ee:	2201      	movs	r2, #1
 8f0:	7002      	strb	r2, [r0, #0]
 8f2:	7908      	ldrb	r0, [r1, #4]
 8f4:	2800      	cmp	r0, #0
 8f6:	f43f af56 	beq.w	7a6 <iot_image::board::edge::common::run+0x25e>
 8fa:	ea5f 70ce 	movs.w	r0, lr, lsl #31
 8fe:	d004      	beq.n	90a <iot_image::board::edge::common::run+0x3c2>
 900:	2002      	movs	r0, #2
 902:	f8a1 b000 	strh.w	fp, [r1]
 906:	7188      	strb	r0, [r1, #6]
 908:	e74d      	b.n	7a6 <iot_image::board::edge::common::run+0x25e>
 90a:	7948      	ldrb	r0, [r1, #5]
 90c:	2801      	cmp	r0, #1
 90e:	bf04      	itt	eq
 910:	2004      	moveq	r0, #4
 912:	7188      	strbeq	r0, [r1, #6]
 914:	e747      	b.n	7a6 <iot_image::board::edge::common::run+0x25e>
 916:	9800      	ldr	r0, [sp, #0]
 918:	ea05 0108 	and.w	r1, r5, r8
 91c:	9c08      	ldr	r4, [sp, #32]
 91e:	4060      	eors	r0, r4
 920:	07c0      	lsls	r0, r0, #31
 922:	4620      	mov	r0, r4
 924:	bf18      	it	ne
 926:	f040 0002 	orrne.w	r0, r0, #2
 92a:	ea41 6000 	orr.w	r0, r1, r0, lsl #24
 92e:	4631      	mov	r1, r6
 930:	f040 002e 	orr.w	r0, r0, #46	; 0x2e
 934:	9014      	str	r0, [sp, #80]	; 0x50
 936:	f8cd b058 	str.w	fp, [sp, #88]	; 0x58
 93a:	9814      	ldr	r0, [sp, #80]	; 0x50
 93c:	901a      	str	r0, [sp, #104]	; 0x68
 93e:	2004      	movs	r0, #4
 940:	9015      	str	r0, [sp, #84]	; 0x54
 942:	a81a      	add	r0, sp, #104	; 0x68
 944:	9014      	str	r0, [sp, #80]	; 0x50
 946:	2004      	movs	r0, #4
 948:	f8cd 906c 	str.w	r9, [sp, #108]	; 0x6c
 94c:	df00      	svc	0
 94e:	9400      	str	r4, [sp, #0]
 950:	2002      	movs	r0, #2
 952:	9a07      	ldr	r2, [sp, #28]
 954:	9008      	str	r0, [sp, #32]
 956:	e62e      	b.n	5b6 <iot_image::board::edge::common::run+0x6e>
 958:	aa11      	add	r2, sp, #68	; 0x44
 95a:	2301      	movs	r3, #1
 95c:	f8dd c00c 	ldr.w	ip, [sp, #12]
 960:	f1b8 0f4f 	cmp.w	r8, #79	; 0x4f
 964:	f802 3019 	strb.w	r3, [r2, r9, lsl #1]
 968:	eb02 0249 	add.w	r2, r2, r9, lsl #1
 96c:	ab12      	add	r3, sp, #72	; 0x48
 96e:	f82a b030 	strh.w	fp, [sl, r0, lsl #3]
 972:	f813 000c 	ldrb.w	r0, [r3, ip]
 976:	f882 8001 	strb.w	r8, [r2, #1]
 97a:	f04f 0202 	mov.w	r2, #2
 97e:	f803 800c 	strb.w	r8, [r3, ip]
 982:	718a      	strb	r2, [r1, #6]
 984:	9904      	ldr	r1, [sp, #16]
 986:	eba1 0000 	sub.w	r0, r1, r0
 98a:	4440      	add	r0, r8
 98c:	9004      	str	r0, [sp, #16]
 98e:	f8ad 004c 	strh.w	r0, [sp, #76]	; 0x4c
 992:	f04f 0000 	mov.w	r0, #0
 996:	bf88      	it	hi
 998:	2001      	movhi	r0, #1
 99a:	9007      	str	r0, [sp, #28]
 99c:	f10c 0001 	add.w	r0, ip, #1
 9a0:	f1b8 0f4f 	cmp.w	r8, #79	; 0x4f
 9a4:	f000 0003 	and.w	r0, r0, #3
 9a8:	9003      	str	r0, [sp, #12]
 9aa:	d930      	bls.n	a0e <iot_image::board::edge::common::run+0x4c6>
 9ac:	402e      	ands	r6, r5
 9ae:	ad14      	add	r5, sp, #80	; 0x50
 9b0:	f046 0009 	orr.w	r0, r6, #9
 9b4:	9014      	str	r0, [sp, #80]	; 0x50
 9b6:	e9cd bb15 	strd	fp, fp, [sp, #84]	; 0x54
 9ba:	a91b      	add	r1, sp, #108	; 0x6c
 9bc:	951b      	str	r5, [sp, #108]	; 0x6c
 9be:	2001      	movs	r0, #1
 9c0:	df00      	svc	0
 9c2:	9008      	str	r0, [sp, #32]
 9c4:	ea46 6008 	orr.w	r0, r6, r8, lsl #24
 9c8:	ae1b      	add	r6, sp, #108	; 0x6c
 9ca:	f040 0029 	orr.w	r0, r0, #41	; 0x29
 9ce:	9014      	str	r0, [sp, #80]	; 0x50
 9d0:	f8cd b058 	str.w	fp, [sp, #88]	; 0x58
 9d4:	4631      	mov	r1, r6
 9d6:	9814      	ldr	r0, [sp, #80]	; 0x50
 9d8:	f64f 7800 	movw	r8, #65280	; 0xff00
 9dc:	901a      	str	r0, [sp, #104]	; 0x68
 9de:	2004      	movs	r0, #4
 9e0:	9015      	str	r0, [sp, #84]	; 0x54
 9e2:	a81a      	add	r0, sp, #104	; 0x68
 9e4:	9014      	str	r0, [sp, #80]	; 0x50
 9e6:	2004      	movs	r0, #4
 9e8:	951b      	str	r5, [sp, #108]	; 0x6c
 9ea:	f2c0 08ff 	movt	r8, #255	; 0xff
 9ee:	df00      	svc	0
 9f0:	9808      	ldr	r0, [sp, #32]
 9f2:	4631      	mov	r1, r6
 9f4:	9014      	str	r0, [sp, #80]	; 0x50
 9f6:	f8cd b058 	str.w	fp, [sp, #88]	; 0x58
 9fa:	9814      	ldr	r0, [sp, #80]	; 0x50
 9fc:	901a      	str	r0, [sp, #104]	; 0x68
 9fe:	2004      	movs	r0, #4
 a00:	9015      	str	r0, [sp, #84]	; 0x54
 a02:	a81a      	add	r0, sp, #104	; 0x68
 a04:	9014      	str	r0, [sp, #80]	; 0x50
 a06:	2004      	movs	r0, #4
 a08:	951b      	str	r5, [sp, #108]	; 0x6c
 a0a:	df00      	svc	0
 a0c:	e023      	b.n	a56 <iot_image::board::edge::common::run+0x50e>
 a0e:	4035      	ands	r5, r6
 a10:	a91b      	add	r1, sp, #108	; 0x6c
 a12:	ea45 6008 	orr.w	r0, r5, r8, lsl #24
 a16:	46b0      	mov	r8, r6
 a18:	f040 0029 	orr.w	r0, r0, #41	; 0x29
 a1c:	9014      	str	r0, [sp, #80]	; 0x50
 a1e:	ae14      	add	r6, sp, #80	; 0x50
 a20:	f8cd b058 	str.w	fp, [sp, #88]	; 0x58
 a24:	9814      	ldr	r0, [sp, #80]	; 0x50
 a26:	901a      	str	r0, [sp, #104]	; 0x68
 a28:	2004      	movs	r0, #4
 a2a:	9015      	str	r0, [sp, #84]	; 0x54
 a2c:	a81a      	add	r0, sp, #104	; 0x68
 a2e:	9014      	str	r0, [sp, #80]	; 0x50
 a30:	2004      	movs	r0, #4
 a32:	961b      	str	r6, [sp, #108]	; 0x6c
 a34:	df00      	svc	0
 a36:	f045 002a 	orr.w	r0, r5, #42	; 0x2a
 a3a:	9014      	str	r0, [sp, #80]	; 0x50
 a3c:	961b      	str	r6, [sp, #108]	; 0x6c
 a3e:	ae1b      	add	r6, sp, #108	; 0x6c
 a40:	9814      	ldr	r0, [sp, #80]	; 0x50
 a42:	901a      	str	r0, [sp, #104]	; 0x68
 a44:	2004      	movs	r0, #4
 a46:	9015      	str	r0, [sp, #84]	; 0x54
 a48:	a81a      	add	r0, sp, #104	; 0x68
 a4a:	9014      	str	r0, [sp, #80]	; 0x50
 a4c:	4631      	mov	r1, r6
 a4e:	f8cd b058 	str.w	fp, [sp, #88]	; 0x58
 a52:	2004      	movs	r0, #4
 a54:	df00      	svc	0
 a56:	9a07      	ldr	r2, [sp, #28]
 a58:	a912      	add	r1, sp, #72	; 0x48
 a5a:	9208      	str	r2, [sp, #32]
 a5c:	9406      	str	r4, [sp, #24]
 a5e:	e599      	b.n	594 <iot_image::board::edge::common::run+0x4c>
 a60:	2000      	movs	r0, #0
 a62:	f1a7 0122 	sub.w	r1, r7, #34	; 0x22
 a66:	9014      	str	r0, [sp, #80]	; 0x50
 a68:	a813      	add	r0, sp, #76	; 0x4c
 a6a:	aa14      	add	r2, sp, #80	; 0x50
 a6c:	f7ff fb38 	bl	e0 <core::panicking::assert_failed>
 a70:	f640 30fc 	movw	r0, #3068	; 0xbfc
 a74:	211e      	movs	r1, #30
 a76:	f2c0 0000 	movt	r0, #0
 a7a:	f000 f827 	bl	acc <core::panicking::panic>
