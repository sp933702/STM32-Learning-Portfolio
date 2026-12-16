/*
 * bsp_exti.c
 *
 *  Created on: 2026年11月24日
 *      Author: user
 */
#include "stm32f1xx.h"
#include "bsp_exti.h"

// s_ 前墜代表宣告為 static
static volatile uint32_t s_exti0_count = 0U;

//***************測試用****************************//
static volatile uint32_t s_exti0_total = 0U;   // 測試用：ISR 觸發總數，永不歸零

void EXTI0_IRQHandler(void)
{
    EXTI->PR = EXTI_PR_PR0_Msk;
    s_exti0_count++;
    s_exti0_total++;      // 測試用
}
//***********************************************//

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


	// 設定 EXTI0 的搶佔優先級
	// SysTick 要讓路給其他中斷
	// UART 收資料要比按鍵優先
	// UART > button > SysTick
	// 搶佔設為 2，子優先設為 0 => 0b1000 0000
	// 6 是魔術數字，用 EXTI0_IRQn 替代
	NVIC -> IP[EXTI0_IRQn] = 0x8UL << 4U;
	// 清理 NVIC 的 pending
	NVIC -> ICPR[EXTI0_IRQn >> 5U] = 0x1UL << EXTI0_IRQn;
	// 開啟 NVIC 的閘門
	// NVIC -> ISER[0] |= 0x1UL << 6U; ISER[0] 寫 0 無用，直接用 = 就好
	NVIC -> ISER[EXTI0_IRQn >> 5U] = 0x1UL << EXTI0_IRQn;
}

//void EXTI0_IRQHandler(void)
//{
//	// 清除 line 0 的 PR
//	EXTI -> PR = EXTI_PR_PR0_Msk;
//	// 計數器紀錄變化次數
//	s_exti0_count ++;
//}

uint32_t BSP_EXTI0_TakeCount(void)
{
	uint32_t count;
	// 存放進來之前的中斷狀態
	uint32_t primask;
	// 讀出目前的 PRIMASK，存到 primask
	// 記住關閉中斷前的阻擋狀態
	primask = __get_PRIMASK();
	// 關閉中斷
	// 進入臨界區進行讀值，避免讀值到賦值的過程中，次數出現非預期變化，並於讀完後關閉
	__disable_irq();
	count = s_exti0_count;
	s_exti0_count = 0U;
	// 恢復關閉中斷前的阻擋狀態
	// 把 PRIMASK 設回 primask
	__set_PRIMASK(primask);
	// 離開臨界區
	//__enable_irq();
	return count;
}
