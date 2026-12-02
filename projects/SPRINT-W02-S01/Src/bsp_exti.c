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


	// 設定分組，控制切在哪個 bit，以分配搶佔和子優先的數量
	// 因為他有多一個 VECTKEY 的機制，所以要先清空再寫入
	// VECTKRY 沒有定義，要自己打
	// 預期會分配各 2 個bit，理由是較平衡
	SCB -> AIRCR = SCB -> AIRCR & ~(SCB_AIRCR_VECTKEYSTAT_Msk | SCB_AIRCR_PRIGROUP_Msk)
					| ((0x5FAUL << 16U) | (0x6UL << 8U));
	// 設定 EXTI0 的搶佔優先級
	// 暫時先將搶佔和子優先都拉到最高，所以都是設為 0，之後有其他 ISR 再來調整
	NVIC -> IP[6] = 0x0UL << 4U;
	// 清理 NVIC 的 pending
	NVIC -> ICPR[0] = 0x1UL << 6U;
	// 開啟 NVIC 的閘門
	NVIC -> ISER[0] |= 0x1UL << 6U;
}

void EXTI0_IRQHandler(void)
{
	// 清除 line 0 的 PR
	EXTI -> PR = EXTI_PR_PR0_Msk;
	// 計數器紀錄變化次數
	g_exti0_count ++;
}
