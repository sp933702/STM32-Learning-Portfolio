/*
 * bsp_exti.c
 *
 *  Created on: 2026年11月24日
 *      Author: user
 */
#include "stm32f1xx.h"
#include "bsp_exti.h"

volatile uint32_t g_exti0_count = 0U;

void BSP_EXTI0_Init(void)
{
	// 賦能
	RCC -> APB2ENR |= RCC_APB2ENR_AFIOEN_Msk;
	// 讀值確認開啟
	(void)RCC -> APB2ENR;
	// 配置外部中斷暫存器 1
	AFIO -> EXTICR[0] = (AFIO -> EXTICR[0] & ~(AFIO_EXTICR1_EXTI0_Msk))
							| AFIO_EXTICR1_EXTI0_PB_Msk;
	// 開啟下降緣觸發，並關閉上升緣觸發
	EXTI -> FTSR |=  EXTI_FTSR_TR0_Msk;
	EXTI -> RTSR &=  ~(EXTI_RTSR_TR0_Msk);
	// 清除 line 0 的 PR
	EXTI -> PR = EXTI_PR_PR0_Msk;
	// 開 IMR 的 line 0
	EXTI -> IMR |= EXTI_IMR_MR0_Msk;

}

void EXTI0_IRQHandler(void)
{
	// 清除 line 0 的 PR
	EXTI -> PR = EXTI_PR_PR0_Msk;
	// 計數器紀錄變化次數
	g_exti0_count ++;
}
