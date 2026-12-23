 548:	b580      	push	{r7, lr}
 54a:	466f      	mov	r7, sp
 54c:	b0a2      	sub	sp, #136	; 0x88
 54e:	f04f 0b00 	mov.w	fp, #0
 552:	f44f 3000 	mov.w	r0, #131072	; 0x20000
 556:	e9cd b013 	strd	fp, r0, [sp, #76]	; 0x4c
 55a:	ae1a      	add	r6, sp, #104	; 0x68
 55c:	e9cd b011 	strd	fp, r0, [sp, #68]	; 0x44
 560:	f1a7 005e 	sub.w	r0, r7, #94	; 0x5e
 564:	9015      	str	r0, [sp, #84]	; 0x54
 566:	a80b      	add	r0, sp, #44	; 0x2c
 568:	f100 0a18 	add.w	sl, r0, #24
 56c:	2000      	movs	r0, #0
 56e:	9005      	str	r0, [sp, #20]
 570:	2002      	movs	r0, #2
 572:	ac21      	add	r4, sp, #132	; 0x84
 574:	a918      	add	r1, sp, #96	; 0x60
 576:	9009      	str	r0, [sp, #36]	; 0x24
 578:	2000      	movs	r0, #0
 57a:	f827 bc5e 	strh.w	fp, [r7, #-94]
 57e:	f8ad b058 	strh.w	fp, [sp, #88]	; 0x58
 582:	f8cd b040 	str.w	fp, [sp, #64]	; 0x40
 586:	f8ad b03c 	strh.w	fp, [sp, #60]	; 0x3c
 58a:	f8ad b038 	strh.w	fp, [sp, #56]	; 0x38
 58e:	f8cd b034 	str.w	fp, [sp, #52]	; 0x34
 592:	f8ad b030 	strh.w	fp, [sp, #48]	; 0x30
 596:	f8ad b02c 	strh.w	fp, [sp, #44]	; 0x2c
 59a:	e9cd bb17 	strd	fp, fp, [sp, #92]	; 0x5c
 59e:	f8ad b064 	strh.w	fp, [sp, #100]	; 0x64
 5a2:	9007      	str	r0, [sp, #28]
 5a4:	9004      	str	r0, [sp, #16]
 5a6:	9001      	str	r0, [sp, #4]
 5a8:	a817      	add	r0, sp, #92	; 0x5c
 5aa:	eb00 0049 	add.w	r0, r0, r9, lsl #1
 5ae:	9006      	str	r0, [sp, #24]
 5b0:	9805      	ldr	r0, [sp, #20]
 5b2:	f020 0003 	bic.w	r0, r0, #3
 5b6:	0580      	lsls	r0, r0, #22
 5b8:	9002      	str	r0, [sp, #8]
 5ba:	9804      	ldr	r0, [sp, #16]
 5bc:	3801      	subs	r0, #1
 5be:	f000 0003 	and.w	r0, r0, #3
 5c2:	4408      	add	r0, r1
 5c4:	9003      	str	r0, [sp, #12]
 5c6:	9208      	str	r2, [sp, #32]
 5c8:	f8cd b070 	str.w	fp, [sp, #112]	; 0x70
 5cc:	4621      	mov	r1, r4
 5ce:	e9cd bb1a 	strd	fp, fp, [sp, #104]	; 0x68
 5d2:	2003      	movs	r0, #3
 5d4:	9621      	str	r6, [sp, #132]	; 0x84
 5d6:	df00      	svc	0
 5d8:	2800      	cmp	r0, #0
 5da:	d0f5      	beq.n	5c8 <iot_image::board::edge::common::run+0x80>
 5dc:	4605      	mov	r5, r0
 5de:	f44f 407f 	mov.w	r0, #65280	; 0xff00
 5e2:	ea00 2015 	and.w	r0, r0, r5, lsr #8
 5e6:	b2a9      	uxth	r1, r5
 5e8:	ea40 2811 	orr.w	r8, r0, r1, lsr #8
 5ec:	b2eb      	uxtb	r3, r5
 5ee:	0e28      	lsrs	r0, r5, #24
 5f0:	2b07      	cmp	r3, #7
 5f2:	f000 80ab 	beq.w	74c <iot_image::board::edge::common::run+0x204>
 5f6:	2b08      	cmp	r3, #8
 5f8:	f000 8077 	beq.w	6ea <iot_image::board::edge::common::run+0x1a2>
 5fc:	2b09      	cmp	r3, #9
 5fe:	bf08      	it	eq
 600:	ebbb 6f15 	cmpeq.w	fp, r5, lsr #24
 604:	f040 80ba 	bne.w	77c <iot_image::board::edge::common::run+0x234>
 608:	9909      	ldr	r1, [sp, #36]	; 0x24
 60a:	b2c9      	uxtb	r1, r1
 60c:	2902      	cmp	r1, #2
 60e:	bf1c      	itt	ne
 610:	9908      	ldrne	r1, [sp, #32]
 612:	f011 0101 	andsne.w	r1, r1, #1
 616:	f000 80b1 	beq.w	77c <iot_image::board::edge::common::run+0x234>
 61a:	9907      	ldr	r1, [sp, #28]
 61c:	4588      	cmp	r8, r1
 61e:	f040 80ad 	bne.w	77c <iot_image::board::edge::common::run+0x234>
 622:	ab18      	add	r3, sp, #96	; 0x60
 624:	2000      	movs	r0, #0
 626:	2100      	movs	r1, #0
 628:	5c5a      	ldrb	r2, [r3, r1]
 62a:	3101      	adds	r1, #1
 62c:	2904      	cmp	r1, #4
 62e:	4410      	add	r0, r2
 630:	d1fa      	bne.n	628 <iot_image::board::edge::common::run+0xe0>
 632:	9905      	ldr	r1, [sp, #20]
 634:	f827 0c22 	strh.w	r0, [r7, #-34]
 638:	b280      	uxth	r0, r0
 63a:	b289      	uxth	r1, r1
 63c:	4281      	cmp	r1, r0
 63e:	f040 8246 	bne.w	ace <iot_image::board::edge::common::run+0x586>
 642:	f8cd b070 	str.w	fp, [sp, #112]	; 0x70
 646:	4621      	mov	r1, r4
 648:	e9cd bb1a 	strd	fp, fp, [sp, #104]	; 0x68
 64c:	200a      	movs	r0, #10
 64e:	9621      	str	r6, [sp, #132]	; 0x84
 650:	df00      	svc	0
 652:	2800      	cmp	r0, #0
 654:	f000 8243 	beq.w	ade <iot_image::board::edge::common::run+0x596>
 658:	9008      	str	r0, [sp, #32]
 65a:	f64f 7000 	movw	r0, #65280	; 0xff00
 65e:	f2c0 00ff 	movt	r0, #255	; 0xff
 662:	4005      	ands	r5, r0
 664:	f045 002d 	orr.w	r0, r5, #45	; 0x2d
 668:	901a      	str	r0, [sp, #104]	; 0x68
 66a:	f04f 0800 	mov.w	r8, #0
 66e:	f10d 0980 	add.w	r9, sp, #128	; 0x80
 672:	981a      	ldr	r0, [sp, #104]	; 0x68
 674:	4621      	mov	r1, r4
 676:	9020      	str	r0, [sp, #128]	; 0x80
 678:	2004      	movs	r0, #4
 67a:	f8cd 8070 	str.w	r8, [sp, #112]	; 0x70
 67e:	901b      	str	r0, [sp, #108]	; 0x6c
 680:	f8cd 9068 	str.w	r9, [sp, #104]	; 0x68
 684:	9621      	str	r6, [sp, #132]	; 0x84
 686:	df00      	svc	0
 688:	9808      	ldr	r0, [sp, #32]
 68a:	4621      	mov	r1, r4
 68c:	901a      	str	r0, [sp, #104]	; 0x68
 68e:	f8cd 8070 	str.w	r8, [sp, #112]	; 0x70
 692:	981a      	ldr	r0, [sp, #104]	; 0x68
 694:	9020      	str	r0, [sp, #128]	; 0x80
 696:	2004      	movs	r0, #4
 698:	e9cd 901a 	strd	r9, r0, [sp, #104]	; 0x68
 69c:	9621      	str	r6, [sp, #132]	; 0x84
 69e:	df00      	svc	0
 6a0:	f8cd 8070 	str.w	r8, [sp, #112]	; 0x70
 6a4:	e9cd 881a 	strd	r8, r8, [sp, #104]	; 0x68
 6a8:	4621      	mov	r1, r4
 6aa:	9621      	str	r6, [sp, #132]	; 0x84
 6ac:	2007      	movs	r0, #7
 6ae:	df00      	svc	0
 6b0:	901a      	str	r0, [sp, #104]	; 0x68
 6b2:	f8cd 8070 	str.w	r8, [sp, #112]	; 0x70
 6b6:	4621      	mov	r1, r4
 6b8:	981a      	ldr	r0, [sp, #104]	; 0x68
 6ba:	9020      	str	r0, [sp, #128]	; 0x80
 6bc:	2004      	movs	r0, #4
 6be:	e9cd 901a 	strd	r9, r0, [sp, #104]	; 0x68
 6c2:	9621      	str	r6, [sp, #132]	; 0x84
 6c4:	df00      	svc	0
 6c6:	9802      	ldr	r0, [sp, #8]
 6c8:	4621      	mov	r1, r4
 6ca:	4328      	orrs	r0, r5
 6cc:	f040 002c 	orr.w	r0, r0, #44	; 0x2c
 6d0:	901a      	str	r0, [sp, #104]	; 0x68
 6d2:	f8cd 8070 	str.w	r8, [sp, #112]	; 0x70
 6d6:	981a      	ldr	r0, [sp, #104]	; 0x68
 6d8:	9020      	str	r0, [sp, #128]	; 0x80
 6da:	2000      	movs	r0, #0
 6dc:	9008      	str	r0, [sp, #32]
 6de:	2004      	movs	r0, #4
 6e0:	e9cd 901a 	strd	r9, r0, [sp, #104]	; 0x68
 6e4:	9621      	str	r6, [sp, #132]	; 0x84
 6e6:	df00      	svc	0
 6e8:	e76e      	b.n	5c8 <iot_image::board::edge::common::run+0x80>
 6ea:	9909      	ldr	r1, [sp, #36]	; 0x24
 6ec:	b2c9      	uxtb	r1, r1
 6ee:	2902      	cmp	r1, #2
 6f0:	d044      	beq.n	77c <iot_image::board::edge::common::run+0x234>
 6f2:	9a08      	ldr	r2, [sp, #32]
 6f4:	07d2      	lsls	r2, r2, #31
 6f6:	d141      	bne.n	77c <iot_image::board::edge::common::run+0x234>
 6f8:	9a07      	ldr	r2, [sp, #28]
 6fa:	4590      	cmp	r8, r2
 6fc:	bf08      	it	eq
 6fe:	4281      	cmpeq	r1, r0
 700:	d13c      	bne.n	77c <iot_image::board::edge::common::run+0x234>
 702:	9a06      	ldr	r2, [sp, #24]
 704:	7811      	ldrb	r1, [r2, #0]
 706:	7850      	ldrb	r0, [r2, #1]
 708:	2901      	cmp	r1, #1
 70a:	f882 b000 	strb.w	fp, [r2]
 70e:	d104      	bne.n	71a <iot_image::board::edge::common::run+0x1d2>
 710:	9903      	ldr	r1, [sp, #12]
 712:	7809      	ldrb	r1, [r1, #0]
 714:	4288      	cmp	r0, r1
 716:	f000 813a 	beq.w	98e <iot_image::board::edge::common::run+0x446>
 71a:	f64f 7000 	movw	r0, #65280	; 0xff00
 71e:	21ff      	movs	r1, #255	; 0xff
 720:	f2c0 00ff 	movt	r0, #255	; 0xff
 724:	f2c0 7100 	movt	r1, #1792	; 0x700
 728:	4028      	ands	r0, r5
 72a:	4408      	add	r0, r1
 72c:	4621      	mov	r1, r4
 72e:	f100 7080 	add.w	r0, r0, #16777216	; 0x1000000
 732:	901a      	str	r0, [sp, #104]	; 0x68
 734:	f8cd b070 	str.w	fp, [sp, #112]	; 0x70
 738:	981a      	ldr	r0, [sp, #104]	; 0x68
 73a:	9020      	str	r0, [sp, #128]	; 0x80
 73c:	2004      	movs	r0, #4
 73e:	901b      	str	r0, [sp, #108]	; 0x6c
 740:	a820      	add	r0, sp, #128	; 0x80
 742:	901a      	str	r0, [sp, #104]	; 0x68
 744:	2004      	movs	r0, #4
 746:	9621      	str	r6, [sp, #132]	; 0x84
 748:	df00      	svc	0
 74a:	e73d      	b.n	5c8 <iot_image::board::edge::common::run+0x80>
 74c:	9909      	ldr	r1, [sp, #36]	; 0x24
 74e:	b2c9      	uxtb	r1, r1
 750:	2902      	cmp	r1, #2
 752:	d113      	bne.n	77c <iot_image::board::edge::common::run+0x234>
 754:	f64f 7c00 	movw	ip, #65280	; 0xff00
 758:	ab0b      	add	r3, sp, #44	; 0x2c
 75a:	f2c0 0cff 	movt	ip, #255	; 0xff
 75e:	2118      	movs	r1, #24
 760:	2000      	movs	r0, #0
 762:	5a5a      	ldrh	r2, [r3, r1]
 764:	4542      	cmp	r2, r8
 766:	d104      	bne.n	772 <iot_image::board::edge::common::run+0x22a>
 768:	eb03 02c0 	add.w	r2, r3, r0, lsl #3
 76c:	7f92      	ldrb	r2, [r2, #30]
 76e:	2a04      	cmp	r2, #4
 770:	d06b      	beq.n	84a <iot_image::board::edge::common::run+0x302>
 772:	3108      	adds	r1, #8
 774:	3001      	adds	r0, #1
 776:	2928      	cmp	r1, #40	; 0x28
 778:	d1f3      	bne.n	762 <iot_image::board::edge::common::run+0x21a>
 77a:	e077      	b.n	86c <iot_image::board::edge::common::run+0x324>
 77c:	f1b8 0f00 	cmp.w	r8, #0
 780:	f000 80d0 	beq.w	924 <iot_image::board::edge::common::run+0x3dc>
 784:	2b01      	cmp	r3, #1
 786:	d121      	bne.n	7cc <iot_image::board::edge::common::run+0x284>
 788:	ebbb 6f55 	cmp.w	fp, r5, lsr #25
 78c:	f040 80ca 	bne.w	924 <iot_image::board::edge::common::run+0x3dc>
 790:	eb0a 00c0 	add.w	r0, sl, r0, lsl #3
 794:	7981      	ldrb	r1, [r0, #6]
 796:	2902      	cmp	r1, #2
 798:	f040 80c4 	bne.w	924 <iot_image::board::edge::common::run+0x3dc>
 79c:	f8bd 1058 	ldrh.w	r1, [sp, #88]	; 0x58
 7a0:	f64f 72ff 	movw	r2, #65535	; 0xffff
 7a4:	23ff      	movs	r3, #255	; 0xff
 7a6:	4291      	cmp	r1, r2
 7a8:	f000 80bd 	beq.w	926 <iot_image::board::edge::common::run+0x3de>
 7ac:	3101      	adds	r1, #1
 7ae:	4541      	cmp	r1, r8
 7b0:	f040 80b9 	bne.w	926 <iot_image::board::edge::common::run+0x3de>
 7b4:	1c81      	adds	r1, r0, #2
 7b6:	f8ad 8058 	strh.w	r8, [sp, #88]	; 0x58
 7ba:	f8a0 8000 	strh.w	r8, [r0]
 7be:	f8c1 b000 	str.w	fp, [r1]
 7c2:	f881 b004 	strb.w	fp, [r1, #4]
 7c6:	f045 0380 	orr.w	r3, r5, #128	; 0x80
 7ca:	e0ac      	b.n	926 <iot_image::board::edge::common::run+0x3de>
 7cc:	2200      	movs	r2, #0
 7ce:	2110      	movs	r1, #16
 7d0:	f83a 6032 	ldrh.w	r6, [sl, r2, lsl #3]
 7d4:	4546      	cmp	r6, r8
 7d6:	d004      	beq.n	7e2 <iot_image::board::edge::common::run+0x29a>
 7d8:	3908      	subs	r1, #8
 7da:	f102 0201 	add.w	r2, r2, #1
 7de:	d1f7      	bne.n	7d0 <iot_image::board::edge::common::run+0x288>
 7e0:	e00a      	b.n	7f8 <iot_image::board::edge::common::run+0x2b0>
 7e2:	eb0a 0cc2 	add.w	ip, sl, r2, lsl #3
 7e6:	46e1      	mov	r9, ip
 7e8:	f819 1f06 	ldrb.w	r1, [r9, #6]!
 7ec:	1e8e      	subs	r6, r1, #2
 7ee:	b2f6      	uxtb	r6, r6
 7f0:	2e02      	cmp	r6, #2
 7f2:	d804      	bhi.n	7fe <iot_image::board::edge::common::run+0x2b6>
 7f4:	2e01      	cmp	r6, #1
 7f6:	d002      	beq.n	7fe <iot_image::board::edge::common::run+0x2b6>
 7f8:	23ff      	movs	r3, #255	; 0xff
 7fa:	ae1a      	add	r6, sp, #104	; 0x68
 7fc:	e093      	b.n	926 <iot_image::board::edge::common::run+0x3de>
 7fe:	3b02      	subs	r3, #2
 800:	2b04      	cmp	r3, #4
 802:	d8f9      	bhi.n	7f8 <iot_image::board::edge::common::run+0x2b0>
 804:	f20f 060c 	addw	r6, pc, #12
 808:	f10c 0e02 	add.w	lr, ip, #2
 80c:	eb06 0683 	add.w	r6, r6, r3, lsl #2
 810:	46b7      	mov	pc, r6
 812:	bf00      	nop
 814:	f000 b808 	b.w	828 <iot_image::board::edge::common::run+0x2e0>
 818:	f000 b87f 	b.w	91a <iot_image::board::edge::common::run+0x3d2>
 81c:	f000 b840 	b.w	8a0 <iot_image::board::edge::common::run+0x358>
 820:	f000 b847 	b.w	8b2 <iot_image::board::edge::common::run+0x36a>
 824:	f000 b837 	b.w	896 <iot_image::board::edge::common::run+0x34e>
 828:	f89e 1000 	ldrb.w	r1, [lr]
 82c:	2900      	cmp	r1, #0
 82e:	d1e3      	bne.n	7f8 <iot_image::board::edge::common::run+0x2b0>
 830:	ae1a      	add	r6, sp, #104	; 0x68
 832:	0e69      	lsrs	r1, r5, #25
 834:	23ff      	movs	r3, #255	; 0xff
 836:	293e      	cmp	r1, #62	; 0x3e
 838:	d875      	bhi.n	926 <iot_image::board::edge::common::run+0x3de>
 83a:	f89c 1003 	ldrb.w	r1, [ip, #3]
 83e:	07c9      	lsls	r1, r1, #31
 840:	d171      	bne.n	926 <iot_image::board::edge::common::run+0x3de>
 842:	9915      	ldr	r1, [sp, #84]	; 0x54
 844:	4673      	mov	r3, lr
 846:	5488      	strb	r0, [r1, r2]
 848:	e089      	b.n	95e <iot_image::board::edge::common::run+0x416>
 84a:	9915      	ldr	r1, [sp, #84]	; 0x54
 84c:	5c0e      	ldrb	r6, [r1, r0]
 84e:	2e7d      	cmp	r6, #125	; 0x7d
 850:	d80c      	bhi.n	86c <iot_image::board::edge::common::run+0x324>
 852:	f04f 0900 	mov.w	r9, #0
 856:	2104      	movs	r1, #4
 858:	aa17      	add	r2, sp, #92	; 0x5c
 85a:	f812 2019 	ldrb.w	r2, [r2, r9, lsl #1]
 85e:	2a01      	cmp	r2, #1
 860:	f040 80bb 	bne.w	9da <iot_image::board::edge::common::run+0x492>
 864:	3902      	subs	r1, #2
 866:	f109 0901 	add.w	r9, r9, #1
 86a:	d1f5      	bne.n	858 <iot_image::board::edge::common::run+0x310>
 86c:	21ff      	movs	r1, #255	; 0xff
 86e:	ea05 000c 	and.w	r0, r5, ip
 872:	f2c0 7100 	movt	r1, #1792	; 0x700
 876:	4308      	orrs	r0, r1
 878:	901a      	str	r0, [sp, #104]	; 0x68
 87a:	ae1a      	add	r6, sp, #104	; 0x68
 87c:	f8cd b070 	str.w	fp, [sp, #112]	; 0x70
 880:	4621      	mov	r1, r4
 882:	981a      	ldr	r0, [sp, #104]	; 0x68
 884:	9020      	str	r0, [sp, #128]	; 0x80
 886:	2004      	movs	r0, #4
 888:	901b      	str	r0, [sp, #108]	; 0x6c
 88a:	a820      	add	r0, sp, #128	; 0x80
 88c:	901a      	str	r0, [sp, #104]	; 0x68
 88e:	2004      	movs	r0, #4
 890:	9621      	str	r6, [sp, #132]	; 0x84
 892:	df00      	svc	0
 894:	e698      	b.n	5c8 <iot_image::board::edge::common::run+0x80>
 896:	ae1a      	add	r6, sp, #104	; 0x68
 898:	07c8      	lsls	r0, r1, #31
 89a:	464b      	mov	r3, r9
 89c:	d142      	bne.n	924 <iot_image::board::edge::common::run+0x3dc>
 89e:	e05e      	b.n	95e <iot_image::board::edge::common::run+0x416>
 8a0:	f89c 0003 	ldrb.w	r0, [ip, #3]
 8a4:	ae1a      	add	r6, sp, #104	; 0x68
 8a6:	b3e8      	cbz	r0, 924 <iot_image::board::edge::common::run+0x3dc>
 8a8:	4663      	mov	r3, ip
 8aa:	f813 0f04 	ldrb.w	r0, [r3, #4]!
 8ae:	bbc8      	cbnz	r0, 924 <iot_image::board::edge::common::run+0x3dc>
 8b0:	e055      	b.n	95e <iot_image::board::edge::common::run+0x416>
 8b2:	f89e 0000 	ldrb.w	r0, [lr]
 8b6:	2800      	cmp	r0, #0
 8b8:	d09e      	beq.n	7f8 <iot_image::board::edge::common::run+0x2b0>
 8ba:	4663      	mov	r3, ip
 8bc:	ae1a      	add	r6, sp, #104	; 0x68
 8be:	f813 0f05 	ldrb.w	r0, [r3, #5]!
 8c2:	bb78      	cbnz	r0, 924 <iot_image::board::edge::common::run+0x3dc>
 8c4:	eb02 0042 	add.w	r0, r2, r2, lsl #1
 8c8:	a90b      	add	r1, sp, #44	; 0x2c
 8ca:	eb01 0280 	add.w	r2, r1, r0, lsl #2
 8ce:	6890      	ldr	r0, [r2, #8]
 8d0:	2801      	cmp	r0, #1
 8d2:	f200 810b 	bhi.w	aec <iot_image::board::edge::common::run+0x5a4>
 8d6:	f832 1020 	ldrh.w	r1, [r2, r0, lsl #2]
 8da:	2900      	cmp	r1, #0
 8dc:	bf18      	it	ne
 8de:	f1c0 0001 	rsbne	r0, r0, #1
 8e2:	f832 1020 	ldrh.w	r1, [r2, r0, lsl #2]
 8e6:	b9e9      	cbnz	r1, 924 <iot_image::board::edge::common::run+0x3dc>
 8e8:	eb02 0080 	add.w	r0, r2, r0, lsl #2
 8ec:	2101      	movs	r1, #1
 8ee:	f8a0 8002 	strh.w	r8, [r0, #2]
 8f2:	8001      	strh	r1, [r0, #0]
 8f4:	6890      	ldr	r0, [r2, #8]
 8f6:	2801      	cmp	r0, #1
 8f8:	f200 80f8 	bhi.w	aec <iot_image::board::edge::common::run+0x5a4>
 8fc:	f832 1020 	ldrh.w	r1, [r2, r0, lsl #2]
 900:	f822 b020 	strh.w	fp, [r2, r0, lsl #2]
 904:	b171      	cbz	r1, 924 <iot_image::board::edge::common::run+0x3dc>
 906:	eb02 0080 	add.w	r0, r2, r0, lsl #2
 90a:	6891      	ldr	r1, [r2, #8]
 90c:	8840      	ldrh	r0, [r0, #2]
 90e:	f1c1 0101 	rsb	r1, r1, #1
 912:	6091      	str	r1, [r2, #8]
 914:	4540      	cmp	r0, r8
 916:	d105      	bne.n	924 <iot_image::board::edge::common::run+0x3dc>
 918:	e021      	b.n	95e <iot_image::board::edge::common::run+0x416>
 91a:	4663      	mov	r3, ip
 91c:	ae1a      	add	r6, sp, #104	; 0x68
 91e:	f813 0f03 	ldrb.w	r0, [r3, #3]!
 922:	b1b8      	cbz	r0, 954 <iot_image::board::edge::common::run+0x40c>
 924:	23ff      	movs	r3, #255	; 0xff
 926:	f64f 7000 	movw	r0, #65280	; 0xff00
 92a:	b2d9      	uxtb	r1, r3
 92c:	f2c0 00ff 	movt	r0, #255	; 0xff
 930:	4028      	ands	r0, r5
 932:	ea40 6005 	orr.w	r0, r0, r5, lsl #24
 936:	4308      	orrs	r0, r1
 938:	901a      	str	r0, [sp, #104]	; 0x68
 93a:	f8cd b070 	str.w	fp, [sp, #112]	; 0x70
 93e:	4621      	mov	r1, r4
 940:	981a      	ldr	r0, [sp, #104]	; 0x68
 942:	9020      	str	r0, [sp, #128]	; 0x80
 944:	2004      	movs	r0, #4
 946:	901b      	str	r0, [sp, #108]	; 0x6c
 948:	a820      	add	r0, sp, #128	; 0x80
 94a:	901a      	str	r0, [sp, #104]	; 0x68
 94c:	2004      	movs	r0, #4
 94e:	9621      	str	r6, [sp, #132]	; 0x84
 950:	df00      	svc	0
 952:	e639      	b.n	5c8 <iot_image::board::edge::common::run+0x80>
 954:	f89e 0000 	ldrb.w	r0, [lr]
 958:	b908      	cbnz	r0, 95e <iot_image::board::edge::common::run+0x416>
 95a:	07c8      	lsls	r0, r1, #31
 95c:	d0e2      	beq.n	924 <iot_image::board::edge::common::run+0x3dc>
 95e:	2001      	movs	r0, #1
 960:	7018      	strb	r0, [r3, #0]
 962:	f89c 0004 	ldrb.w	r0, [ip, #4]
 966:	2800      	cmp	r0, #0
 968:	f43f af2d 	beq.w	7c6 <iot_image::board::edge::common::run+0x27e>
 96c:	f899 0000 	ldrb.w	r0, [r9]
 970:	b128      	cbz	r0, 97e <iot_image::board::edge::common::run+0x436>
 972:	2002      	movs	r0, #2
 974:	f8ac b000 	strh.w	fp, [ip]
 978:	f88c 0006 	strb.w	r0, [ip, #6]
 97c:	e723      	b.n	7c6 <iot_image::board::edge::common::run+0x27e>
 97e:	f89c 0005 	ldrb.w	r0, [ip, #5]
 982:	2801      	cmp	r0, #1
 984:	bf04      	itt	eq
 986:	2004      	moveq	r0, #4
 988:	f889 0000 	strbeq.w	r0, [r9]
 98c:	e71b      	b.n	7c6 <iot_image::board::edge::common::run+0x27e>
 98e:	9801      	ldr	r0, [sp, #4]
 990:	f64f 7100 	movw	r1, #65280	; 0xff00
 994:	f8dd 8024 	ldr.w	r8, [sp, #36]	; 0x24
 998:	f2c0 01ff 	movt	r1, #255	; 0xff
 99c:	4029      	ands	r1, r5
 99e:	ea80 0008 	eor.w	r0, r0, r8
 9a2:	07c0      	lsls	r0, r0, #31
 9a4:	4640      	mov	r0, r8
 9a6:	bf18      	it	ne
 9a8:	f040 0002 	orrne.w	r0, r0, #2
 9ac:	ea41 6000 	orr.w	r0, r1, r0, lsl #24
 9b0:	4621      	mov	r1, r4
 9b2:	f040 002e 	orr.w	r0, r0, #46	; 0x2e
 9b6:	901a      	str	r0, [sp, #104]	; 0x68
 9b8:	f8cd b070 	str.w	fp, [sp, #112]	; 0x70
 9bc:	981a      	ldr	r0, [sp, #104]	; 0x68
 9be:	9020      	str	r0, [sp, #128]	; 0x80
 9c0:	2004      	movs	r0, #4
 9c2:	901b      	str	r0, [sp, #108]	; 0x6c
 9c4:	a820      	add	r0, sp, #128	; 0x80
 9c6:	901a      	str	r0, [sp, #104]	; 0x68
 9c8:	2004      	movs	r0, #4
 9ca:	9621      	str	r6, [sp, #132]	; 0x84
 9cc:	df00      	svc	0
 9ce:	f8cd 8004 	str.w	r8, [sp, #4]
 9d2:	2002      	movs	r0, #2
 9d4:	9a08      	ldr	r2, [sp, #32]
 9d6:	9009      	str	r0, [sp, #36]	; 0x24
 9d8:	e5f5      	b.n	5c6 <iot_image::board::edge::common::run+0x7e>
 9da:	aa17      	add	r2, sp, #92	; 0x5c
 9dc:	2101      	movs	r1, #1
 9de:	ab18      	add	r3, sp, #96	; 0x60
 9e0:	f82a b030 	strh.w	fp, [sl, r0, lsl #3]
 9e4:	eb0a 00c0 	add.w	r0, sl, r0, lsl #3
 9e8:	f802 1019 	strb.w	r1, [r2, r9, lsl #1]
 9ec:	eb02 0249 	add.w	r2, r2, r9, lsl #1
 9f0:	2e4f      	cmp	r6, #79	; 0x4f
 9f2:	9904      	ldr	r1, [sp, #16]
 9f4:	7056      	strb	r6, [r2, #1]
 9f6:	f04f 0202 	mov.w	r2, #2
 9fa:	7182      	strb	r2, [r0, #6]
 9fc:	f813 e001 	ldrb.w	lr, [r3, r1]
 a00:	9805      	ldr	r0, [sp, #20]
 a02:	545e      	strb	r6, [r3, r1]
 a04:	eba0 000e 	sub.w	r0, r0, lr
 a08:	4430      	add	r0, r6
 a0a:	9005      	str	r0, [sp, #20]
 a0c:	f8ad 0064 	strh.w	r0, [sp, #100]	; 0x64
 a10:	f04f 0000 	mov.w	r0, #0
 a14:	bf88      	it	hi
 a16:	2001      	movhi	r0, #1
 a18:	9008      	str	r0, [sp, #32]
 a1a:	1c48      	adds	r0, r1, #1
 a1c:	2e4f      	cmp	r6, #79	; 0x4f
 a1e:	f000 0003 	and.w	r0, r0, #3
 a22:	9004      	str	r0, [sp, #16]
 a24:	d92a      	bls.n	a7c <iot_image::board::edge::common::run+0x534>
 a26:	ea05 050c 	and.w	r5, r5, ip
 a2a:	e9cd bb1b 	strd	fp, fp, [sp, #108]	; 0x6c
 a2e:	f045 0009 	orr.w	r0, r5, #9
 a32:	901a      	str	r0, [sp, #104]	; 0x68
 a34:	a81a      	add	r0, sp, #104	; 0x68
 a36:	9021      	str	r0, [sp, #132]	; 0x84
 a38:	4621      	mov	r1, r4
 a3a:	2001      	movs	r0, #1
 a3c:	df00      	svc	0
 a3e:	9009      	str	r0, [sp, #36]	; 0x24
 a40:	ea45 6006 	orr.w	r0, r5, r6, lsl #24
 a44:	ae1a      	add	r6, sp, #104	; 0x68
 a46:	f040 0029 	orr.w	r0, r0, #41	; 0x29
 a4a:	901a      	str	r0, [sp, #104]	; 0x68
 a4c:	f8cd b070 	str.w	fp, [sp, #112]	; 0x70
 a50:	ad20      	add	r5, sp, #128	; 0x80
 a52:	981a      	ldr	r0, [sp, #104]	; 0x68
 a54:	4621      	mov	r1, r4
 a56:	9020      	str	r0, [sp, #128]	; 0x80
 a58:	2004      	movs	r0, #4
 a5a:	901b      	str	r0, [sp, #108]	; 0x6c
 a5c:	951a      	str	r5, [sp, #104]	; 0x68
 a5e:	9621      	str	r6, [sp, #132]	; 0x84
 a60:	df00      	svc	0
 a62:	9809      	ldr	r0, [sp, #36]	; 0x24
 a64:	4621      	mov	r1, r4
 a66:	901a      	str	r0, [sp, #104]	; 0x68
 a68:	f8cd b070 	str.w	fp, [sp, #112]	; 0x70
 a6c:	981a      	ldr	r0, [sp, #104]	; 0x68
 a6e:	9020      	str	r0, [sp, #128]	; 0x80
 a70:	2004      	movs	r0, #4
 a72:	e9cd 501a 	strd	r5, r0, [sp, #104]	; 0x68
 a76:	9621      	str	r6, [sp, #132]	; 0x84
 a78:	df00      	svc	0
 a7a:	e022      	b.n	ac2 <iot_image::board::edge::common::run+0x57a>
 a7c:	ea05 050c 	and.w	r5, r5, ip
 a80:	4621      	mov	r1, r4
 a82:	ea45 6006 	orr.w	r0, r5, r6, lsl #24
 a86:	ae1a      	add	r6, sp, #104	; 0x68
 a88:	f040 0029 	orr.w	r0, r0, #41	; 0x29
 a8c:	901a      	str	r0, [sp, #104]	; 0x68
 a8e:	f8cd b070 	str.w	fp, [sp, #112]	; 0x70
 a92:	981a      	ldr	r0, [sp, #104]	; 0x68
 a94:	9020      	str	r0, [sp, #128]	; 0x80
 a96:	2004      	movs	r0, #4
 a98:	901b      	str	r0, [sp, #108]	; 0x6c
 a9a:	a820      	add	r0, sp, #128	; 0x80
 a9c:	901a      	str	r0, [sp, #104]	; 0x68
 a9e:	2004      	movs	r0, #4
 aa0:	9621      	str	r6, [sp, #132]	; 0x84
 aa2:	df00      	svc	0
 aa4:	f045 002a 	orr.w	r0, r5, #42	; 0x2a
 aa8:	901a      	str	r0, [sp, #104]	; 0x68
 aaa:	f8cd b070 	str.w	fp, [sp, #112]	; 0x70
 aae:	4621      	mov	r1, r4
 ab0:	981a      	ldr	r0, [sp, #104]	; 0x68
 ab2:	9020      	str	r0, [sp, #128]	; 0x80
 ab4:	2004      	movs	r0, #4
 ab6:	901b      	str	r0, [sp, #108]	; 0x6c
 ab8:	a820      	add	r0, sp, #128	; 0x80
 aba:	901a      	str	r0, [sp, #104]	; 0x68
 abc:	2004      	movs	r0, #4
 abe:	9621      	str	r6, [sp, #132]	; 0x84
 ac0:	df00      	svc	0
 ac2:	9a08      	ldr	r2, [sp, #32]
 ac4:	a918      	add	r1, sp, #96	; 0x60
 ac6:	9209      	str	r2, [sp, #36]	; 0x24
 ac8:	f8cd 801c 	str.w	r8, [sp, #28]
 acc:	e56c      	b.n	5a8 <iot_image::board::edge::common::run+0x60>
 ace:	2000      	movs	r0, #0
 ad0:	f1a7 0122 	sub.w	r1, r7, #34	; 0x22
 ad4:	901a      	str	r0, [sp, #104]	; 0x68
 ad6:	a819      	add	r0, sp, #100	; 0x64
 ad8:	aa1a      	add	r2, sp, #104	; 0x68
 ada:	f7ff fb01 	bl	e0 <core::panicking::assert_failed>
 ade:	f640 4070 	movw	r0, #3184	; 0xc70
 ae2:	211e      	movs	r1, #30
 ae4:	f2c0 0000 	movt	r0, #0
 ae8:	f000 f82a 	bl	b40 <core::panicking::panic>
 aec:	2102      	movs	r1, #2
 aee:	f000 f81f 	bl	b30 <core::panicking::panic_bounds_check>
