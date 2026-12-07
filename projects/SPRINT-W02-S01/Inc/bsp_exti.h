/*
 * bsp_exti.h
 *
 *  Created on: 2026年11月24日
 *      Author: user
 */

#ifndef BSP_EXTI_H_
#define BSP_EXTI_H_

// 有使用到 uint32_t
#include <stdint.h>

void BSP_EXTI0_Init(void);
uint32_t BSP_EXTI0_TakeCount(void);

#endif /* BSP_EXTI_H_ */
