# SPRINT-W02-S01：EXTI + NVIC（暫存器）

- 狀態：**進行中**
- 階段：中斷與通訊　主題：EXTI
- 進行次數：10 次（最近一次：2026-12-17）
- 程式碼：[projects/SPRINT-W02-S01](../../projects/SPRINT-W02-S01)

## 任務內容

AFIO_EXTICR 選 PB0，設定 EXTI IMR/FTSR，NVIC 設優先權並致能；ISR 中清除 PR 旗標

## 完成標準

故意不清 PR 觀察現象並解釋；能說明搶佔優先權與子優先權；ISR 該做與不該做的事

## 必學範圍

- [x] AFIO_EXTICR 選腳位；EXTI 的 IMR、RTSR、FTSR
- [x] PR 寫 1 清除，以及為什麼不能用讀改寫
- [x] NVIC：致能、優先權分組、搶佔優先權與子優先權
- [x] 向量表和 handler 名稱的對應
- [x] ISR 該做與不該做的事
- [x] ISR 與主迴圈共享變數：volatile、臨界區（暫時關中斷）、非原子操作造成的競爭
- [x] 中斷延遲與巢狀中斷的概念
- [ ] 按鍵用 EXTI 和用輪詢去彈跳的比較

## 問題與筆記

### [解法] 2026-11-26 22:46

【解法】EXTI 第一步：用 AFIO_EXTICR1 把 PB0 接到 EXTI0
**先開 AFIO 時脈並讀回一次，再只改 EXTICR1 的 bit [3:0] = 0001**

- 為什麼：每個 port 的第 0 腳（PA0、PB0、PC0…）共用 EXTI line 0，由 AFIO 選接哪個 port；不設定預設是 PA0，按 PB0 完全不會觸發
- 一條 line 同一時間只能接一個 port → PA0 和 PB0 不能同時當中斷來源

| 暫存器 | 欄位（bit） | 設定值 | 代表什麼 | 為什麼選這個值 |
|---|---|---|---|---|
| `RCC->APB2ENR` | AFIOEN（0） | `1` | 開 AFIO 時脈 | 沒開時寫 AFIO 會被忽略 |
| `AFIO->EXTICR[0]` | EXTI0（3:0） | `0001` | line 0 接 PB0 | 按鍵在 PB0 |
| `AFIO->EXTICR[0]` | EXTI1～3（15:4） | 不動 | 其他 line 的來源 | 只清自己的欄位 |

- 預期值：`RCC_APB2ENR` = `0x19`（AFIOEN + IOPBEN + IOPCEN），`AFIO_EXTICR1` = `0x00000001`
- 為什麼是這個順序：先開時脈 → 讀回一次 → 才寫 EXTICR；寫 EXTICR 之後才設定 EXTI 和 NVIC，否則中斷開了卻接到 PA0

```c
void BSP_EXTI0_Init(void)
{
    RCC->APB2ENR |= RCC_APB2ENR_AFIOEN_Msk;
    (void)RCC->APB2ENR;   // errata：等開時脈的寫入完成，值一定是 1，不用檢查

    AFIO->EXTICR[0] = (AFIO->EXTICR[0] & ~AFIO_EXTICR1_EXTI0_Msk)
                    | AFIO_EXTICR1_EXTI0_PB_Msk;
}
```

### [問題] 2026-11-26 22:46

【問題】把 RCC_APB2RSTR 當成 RCC_APB2ENR，查到錯的 bit
**開時脈要看 APB2ENR（致能），描述寫「復位」的是 APB2RSTR**

- 錯在哪：查 AFIO 時脈時答成「bit 3，1 = 復位 IO 端口 B」，那是 `RCC_APB2RSTR` 的 IOPBRST
- 原因：兩個暫存器的 bit 排列幾乎一樣，只差在描述是「時鐘開啟」還是「復位」
- 正確：`RCC_APB2ENR` 的 AFIOEN 在 **bit 0**，1 = 開 AFIO 時脈
- 判斷方法：看欄位名稱結尾，`...EN` 是開時脈，`...RST` 是復位

### [問題] 2026-11-26 22:47

【問題】手冊的 AFIO_EXTICR1 寫成 AFIO->EXTICR[1]
**CMSIS 把 EXTICR1～4 宣告成陣列 EXTICR[4]，索引從 0 開始，EXTICR1 是 EXTICR[0]**

- 錯在哪：先寫 `AFIO->EXTICR1`（編譯錯誤：沒有這個成員），再改成 `EXTICR[1]`
- `EXTICR[1]` 實際上是 `AFIO_EXTICR2`（偏移 `0x0C`），會改到 EXTI4～7 的來源，EXTI0 完全沒設到
- 驗證方法：用手冊的位址偏移對 struct 的排法

| struct 成員 | 偏移 | 手冊名稱 |
|---|---|---|
| `EVCR` | `0x00` | AFIO_EVCR |
| `MAPR` | `0x04` | AFIO_MAPR |
| `EXTICR[0]` | `0x08` | AFIO_EXTICR1 |
| `EXTICR[1]` | `0x0C` | AFIO_EXTICR2 |

- 原則：CMSIS 不一定照手冊命名，編譯器報「no member named」時去 `stm32f103xb.h` 找 `XXX_TypeDef` 看實際宣告

### [問題] 2026-11-26 22:47

【問題】用 |= 寫多 bit 欄位，以及清除時把整個暫存器清掉
**多 bit 欄位要先用「欄位遮罩取反」只清自己，再 | 新值**

- 錯在哪：`AFIO->EXTICR[0] |= ..._PB_Msk`，原本是 `0010`（PC）的話會變成 `0011`（PD）
- 第二個陷阱：改成先 `& AFIO_EXTICR1_EXTI0_PA`（值是 0）→ 整個暫存器清成 0，EXTI1～3 的設定一起被清掉
- 正確：`& ~AFIO_EXTICR1_EXTI0_Msk`（`0xF`，只有 bit [3:0] 是 1）
- CMSIS 命名陷阱：`AFIO_EXTICR1_EXTI0_PB_Msk`、`..._PD_Msk` 名字叫 Msk，其實是「要寫入的值」；整個欄位的遮罩是 `AFIO_EXTICR1_EXTI0_Msk`

| 巨集 | 值 | 用途 |
|---|---|---|
| `AFIO_EXTICR1_EXTI0_Msk` | `0xF` | 欄位遮罩，取反後清除用 |
| `AFIO_EXTICR1_EXTI0_PB_Msk` | `0x1` | 寫入值：選 PB |
| `AFIO_EXTICR1_EXTI0_PD_Msk` | `0x3` | 寫入值：選 PD |

### [問題] 2026-11-26 22:48

【問題】在 .h 裡把要給 main 呼叫的函式宣告成 static
**static 函式只有同一個 .c 看得到；給別的檔案呼叫的函式不能加 static，並在 .c 裡 include 自己的 .h**

- 錯在哪：`bsp_exti.h` 寫 `static void BSP_EXTI_Init(void);`，`.c` 定義的是 `static void BSP_EXTI0_Init(void)`
- 現象：`defined but not used` 警告；main 呼叫時會找不到函式
- 名字不一致沒被抓到，是因為 `.c` 沒 include 自己的 `.h`
- 正確：公開函式不加 static、宣告放 `.h`；內部輔助函式才加 static，只寫在 `.c`（同 `bsp_gpio.c` 的 `Gpio_Clock_Enable()`）

### [問題] 2026-11-26 23:13

【問題】以為 EXTI_PR 用 |= 清除只會「碰撞」，其實會誤清其他 line
**|= 是讀→OR→寫回；在 rc_w1 的 PR 上，讀回來的 1 寫回去就等於清除，會把還沒處理的 pending 一起清掉**

- 錯在哪：以為 line 0 和 line 5 同時 pending 時，用 `|=` 會讓兩邊的值「碰撞」
- 實際過程（line 0、5 同時 pending，只想清 line 0）：

| 動作 | 值 | 說明 |
|---|---|---|
| 讀 `EXTI->PR` | `0x21` | bit 0、bit 5 都是 1 |
| `\| EXTI_PR_PR0` | `0x21` | 沒變 |
| 寫回 | `0x21` | bit 0、bit 5 都寫 1 → 兩個都被清除，line 5 的事件消失 |

- 正確：`EXTI->PR = EXTI_PR_PR0;`（其他 bit 寫 0，寫 0 沒有作用）
- PR 每個 bit 讀和寫的意義不同：硬體偵測到邊緣時設 1；軟體讀到 1 = pending；軟體寫 1 = 清除；寫 0 = 沒作用

| 暫存器類型 | 例子 | 寫法 | 原因 |
|---|---|---|---|
| rw | `RCC_APB2ENR`、`EXTI_IMR`、`EXTI_FTSR` | `\|=`／`&= ~` | 要保留其他 bit |
| rc_w1 | `EXTI_PR` | `=` | 寫 0 沒作用；讀改寫會誤清 |
| 只認寫 1 | `GPIOx_BSRR` | `=` | 寫 0 沒作用 |

### [筆記] 2026-11-26 23:14

【筆記】EXTI 的 IMR 與 EMR：中斷和事件差在哪
**IMR 開了送中斷請求給 NVIC、CPU 會跑 ISR；EMR 開了只送事件脈衝，不跑 ISR**

| 暫存器 | 開了之後 | 進 ISR | 用途 |
|---|---|---|---|
| `EXTI_IMR` | 中斷請求 → NVIC | 會 | 要 CPU 執行 handler |
| `EXTI_EMR` | 事件脈衝 | 不會 | 從 `WFE` 喚醒、觸發其他周邊 |

- line 編號 = 腳位編號：PB0 用 line 0（bit 0），port 由 AFIO 的 `EXTICR` 選
- 按鍵上拉接 GND：按下 1→0 是下降緣 → `EXTI_FTSR`；`RTSR`、`FTSR` 都設則按下、放開各觸發一次
- F1 的 EXTI 沒有 RCC 時脈開關，要開的是 AFIO（`RCC_APB2ENR` 的 AFIOEN）

### [解法] 2026-11-30 21:44

【解法】EXTI 第二步：設定 line 0 的邊緣、清 PR、開 IMR
**順序是「選邊緣 → 清 PR → 開 IMR」；rw 暫存器讀改寫，PR 直接寫 1**

- 為什麼：AFIO 只負責把 PB0 接進 line 0；什麼邊緣算事件、要不要送給 NVIC 由 EXTI 決定。沒開 IMR → 有邊緣也不會產生中斷；邊緣選錯 → 放開才觸發

| 暫存器 | 欄位（bit） | 設定值 | 寫法 | 代表什麼 | 為什麼選這個值 |
|---|---|---|---|---|---|
| `EXTI->FTSR` | TR0（0） | `1` | `\|=` | 偵測下降緣 | 上拉按鍵，按下是 1→0 |
| `EXTI->RTSR` | TR0（0） | `0` | `&= ~` | 不偵測上升緣 | 放開時不觸發 |
| `EXTI->PR` | PR0（0） | 寫 `1` | `=` | 清除 line 0 pending | 清掉設定過程留下的假事件 |
| `EXTI->IMR` | MR0（0） | `1` | `\|=` | 開放 line 0 中斷請求 | 要讓 CPU 跑 ISR |

- 預期值（剛初始化、沒按鍵）：`IMR` = `0x1`、`FTSR` = `0x1`、`RTSR` = `0x0`、`PR` = `0x0`
- 為什麼是這個順序：
  - 切換 AFIO 來源、改觸發條件、腳位抖動都可能留下假 pending → 要在開 IMR **之前**清掉
  - 先開 IMR 再清 PR：假 pending 已經送到 NVIC，在 NVIC 那層留下 pending；之後一開 NVIC 就跑一次 ISR，但沒人按鍵（EXTI PR 和 NVIC pending 是兩層）
  - 這一步要在 AFIO 選完腳位之後、開 NVIC 之前

```c
EXTI->FTSR |=  EXTI_FTSR_TR0_Msk;   // 下降緣
EXTI->RTSR &= ~EXTI_RTSR_TR0_Msk;   // 不要上升緣
EXTI->PR    =  EXTI_PR_PR0_Msk;     // 清假 pending（rc_w1，直接寫）
EXTI->IMR  |=  EXTI_IMR_MR0_Msk;    // 最後才開放中斷請求
```

### [筆記] 2026-11-30 21:49

【筆記】EXTI_PR 是旗標不是計數器：沒人清就一直是 1，多次邊緣會合併
**硬體只會把 PR 設 1、不會自己清；pending 期間再來幾次邊緣都還是 1**

- 實驗：NVIC 還沒開、沒有 ISR，執行中按 PB0 → 暫停後看 `EXTI_PR` = `0x1`；連按好幾下仍是 `0x1`
- SFRs 視窗不一定自動更新，暫停後要按 RD 或重新展開才是最新值
- 清除是軟體的責任（在 ISR 裡對 PR 寫 1）
- 每條 line 只有 1 bit → 只能表示「有沒有」，不能表示「幾次」
- 後果：PR 還是 1 的期間又發生的邊緣會被合併 → 事件遺失；ISR 越慢、清 PR 越晚，越容易漏
- 對照：NVIC 也有自己的一層 pending，EXTI 的 PR 只是第一層

### [筆記] 2026-11-30 22:18

【筆記】向量表與 handler 名稱的對應：弱符號與 Default_Handler
**startup 用 .weak 宣告每個 handler、預設別名到 Default_Handler；你寫一個同名的全域函式，連結器就用它取代**

- 呼叫 ISR 的是硬體：中斷發生時，CPU 從向量表讀出 handler 位址並跳過去
- 向量表在 `startup_stm32f103c8tx.s`：

```asm
  .word EXTI0_IRQHandler            /* 向量表裡的一格，存函式位址 */
  .weak EXTI0_IRQHandler            /* 弱符號：允許被別人取代 */
  .thumb_set EXTI0_IRQHandler,Default_Handler   /* 沒人取代 → 等於 Default_Handler */
```

- 連結器規則：其他 `.o` 有同名的**全域（強）符號** → 用它；沒有 → 用別名 `Default_Handler`（無窮迴圈）
- EXTI0 位置：IRQ 6；前 16 格是系統例外 → 第 22 格 → 22 × 4 = `0x58`
- 向量表存的值最低位是 1（Thumb）：handler 在 `0x080001D4`，向量表裡是 `0x080001D5`
- 名字拼錯、加 `static` 都**不會**有編譯或連結錯誤，只會悄悄落到 `Default_Handler`
- 驗證方法：`.map` 搜尋 handler 名稱，位址和 `Default_Handler` 相同就是沒接上

### [問題] 2026-11-30 22:19

【問題】以為 ISR 沒被 main 呼叫，就把 EXTI0_IRQHandler 加上 static
**ISR 是向量表（另一個檔案）用名字連結的，必須是全域函式，不能加 static**

- 錯在哪：`static void EXTI0_IRQHandler(void)`
- 現象：
  - 編譯只有警告 `'EXTI0_IRQHandler' defined but not used`
  - `.map` 裡它出現在 Discarded input sections（被丟掉）
  - 向量表那一格的位址和 `Default_Handler` 一樣（`0x08000640`）→ 中斷一來就卡在無窮迴圈
- 原因：`static` 只有本檔看得到；startup 的弱符號找不到同名全域符號，只好用 `Default_Handler`
- 正確：`void EXTI0_IRQHandler(void)`，不加 static、也不用放進 `.h`（沒有 C 程式會呼叫它）
- 判斷規則：只要別的檔案需要用到這個名字（包括向量表），就不能加 static

### [筆記] 2026-11-30 22:20

【筆記】ISR 裡清 PR 要放開頭，不要放結尾
**PR 像門鈴指示燈：先關燈，處理期間的新事件才能再點亮；最後才關，會把處理期間的新事件一起關掉**

| 放在哪 | ISR 執行中又來一次邊緣 | 結果 |
|---|---|---|
| 開頭 | PR 被重新設 1 → 返回後再進一次 ISR | 事件不遺失 ✅ |
| 結尾 | 新的 PR 被一起清掉 | 事件遺失 ❌ |

- 放結尾的另一個風險：清 PR 的寫入還沒送到 EXTI 就返回 → NVIC 以為請求還在 → 多跑一次 ISR
- 「放開頭會一直進 ISR」只發生在邊緣持續進來時，那代表每次事件都被處理，是正確行為

```c
void EXTI0_IRQHandler(void)
{
    EXTI->PR = EXTI_PR_PR0_Msk;   // 先清：處理期間的新邊緣能再設起 PR
    g_exti0_count++;
}
```

### [筆記] 2026-12-02 22:08

【筆記】搶佔優先權與子優先權
**搶佔優先權決定「能不能打斷正在跑的 ISR」；子優先權只決定「同時在等時誰先」，永遠不能打斷別人**

- 兩種都是數字越小越優先
- 銀行櫃台比喻：搶佔 = VIP 等級（可以打斷櫃員正在服務的人）；子 = 同等級的號碼牌（只決定叫號順序）

| 誰在跑 | 誰來了 | 結果 |
|---|---|---|
| A | B 的搶佔數字比 A 小 | B 打斷 A（巢狀中斷），B 跑完回到 A |
| A | B 的搶佔數字 ≥ A | B 等 A 跑完，不看子優先權 |
| （剛跑完） | B、C 都在等 | 先比搶佔 → 再比子 → 再比 IRQ 編號，小的先 |

- 最常講錯：搶佔相同時，子優先權再小也打不斷正在跑的 ISR
- 例：EXTI0（搶佔 2、子 1）在跑，X（搶佔 2、子 0）來了 → X 等；X 改成搶佔 1 → X 打斷 EXTI0

### [筆記] 2026-12-02 22:08

【筆記】PRIGROUP 與優先權 byte：切法與寫法
**每個中斷有一個 8-bit 優先權 byte，F1 只用高 4 bit；全晶片一份的 PRIGROUP（AIRCR [10:8]）決定這 4 bit 怎麼切成搶佔和子**

| | 位置 | bit 數 | 份數 |
|---|---|---|---|
| `PRIGROUP` | `SCB_AIRCR` [10:8] | 3（值 0～7） | 全晶片一份 |
| 優先權 byte（IRQ） | `NVIC->IP[IRQ 編號]`（`NVIC_IPR`） | 8，只用 [7:4] | 每個中斷一份 |
| 優先權 byte（系統例外，如 SysTick） | `SCB->SHP[]`（`SCB_SHPRx`） | 8，只用 [7:4] | 每個例外一份 |

| `PRIGROUP` | 搶佔 bit | 子 bit | 搶佔範圍 | 子範圍 |
|---|---|---|---|---|
| 0～3 | [7:4] | 無 | 0～15 | 0 |
| 4 | [7:5] | [4] | 0～7 | 0～1 |
| 5 | [7:6] | [5:4] | 0～3 | 0～3 |
| 6 | [7] | [6:4] | 0～1 | 0～7 |
| 7 | 無 | [7:4] | 0 | 0～15 |

- `PRIGROUP` 3 bit：ARM 允許最多 8 bit 優先權，有 8 個切點；F1 只做 4 bit，所以 0～3 效果相同
- IRQ 6 在 `IPR1` [23:16]：6 ÷ 4 = 1（第 1 個 IPR），6 % 4 = 2（第 2 個 byte）；CMSIS 直接用 `NVIC->IP[6]`
- 值要左移 4：`NVIC->IP[6] = 5;` 會變成優先權 0（最高）；正確是 `5 << 4` = `0x50`（`__NVIC_PRIO_BITS` = 4）
- 例：`PRIGROUP = 5`，`0x60` = `0110 0000` → `01 \| 10` → 搶佔 1、子 2；搶佔 2、子 1 → `1001 0000` = `0x90`

### [筆記] 2026-12-02 22:09

【筆記】SCB_AIRCR 的鑰匙 VECTKEY：為什麼 |= 寫不進去
**寫 AIRCR 時 [31:16] 必須是 0x05FA，否則整次寫入被忽略；但讀出來永遠是 0xFA05，所以讀改寫一定失敗**

- 為什麼上鎖：AIRCR 裡有 `SYSRESETREQ`（寫 1 整顆晶片重設），防止亂寫的指標誤觸
- 讀出值和鑰匙故意不同：讓「讀出來再寫回去」這種寫法必定開不了鎖

| 寫法 | 寫回去的 [31:16] | 結果 |
|---|---|---|
| `SCB->AIRCR \|= (5UL << 8);` | `0xFA05` | 被忽略，PRIGROUP 沒改 |
| `SCB->AIRCR \|= (0x05FAUL << 16) \| (5UL << 8);` | `0xFA05 \| 0x05FA` = `0xFFFF` | 被忽略 |

- 不會有任何錯誤訊息，只能用 debugger 讀回 PRIGROUP 才發現
- 正確做法：讀 → 清掉 [31:16] 和 PRIGROUP 欄位 → OR 上 `0x05FA << 16` 和新的 PRIGROUP → 寫回（同 EXTICR 的「先清欄位再填值」）

### [問題] 2026-12-02 22:10

【問題】算向量表位址時直接加 IRQ 編號，沒有乘 4
**每個向量 4 bytes：IRQ n 的位址 = 0x40 + n × 4**

- 錯在哪：IRQ 6 算成 `0x40 + 0x9F` = `0xDF`
- 正確：`0x40 + 6 × 4` = `0x58`（前 16 格系統例外 × 4 = `0x40`）
- 快速檢查：向量位址一定是 4 的倍數，奇數或不能被 4 整除的就是算錯

### [筆記] 2026-12-02 22:23

【筆記】中斷要過兩關：EXTI 的 PR 和 NVIC 的 pending
**EXTI 的 PR 由軟體清；NVIC 的 pending 在 CPU 進入 ISR 時由硬體清；NVIC 閘門（ISER）關著時 pending 照樣會被記下**

```text
PB0 邊緣 → EXTI PR = 1 →（IMR = 1）→ EXTI 舉手 → NVIC pending = 1 →（ISER = 1、優先權夠）→ 進 ISR
```

| | EXTI 的 `PR` | NVIC 的 pending |
|---|---|---|
| 屬於 | ST 周邊 | Cortex-M3 核心 |
| 何時變 1 | 選定的邊緣發生 | EXTI 舉手（PR = 1 且 IMR = 1） |
| 誰清 | 軟體（ISR 裡寫 1） | 硬體（進入 ISR 時自動清） |
| 閘門關著時 | 照樣變 1 | 照樣記下 |
| 手動清除 | `EXTI->PR = EXTI_PR_PR0_Msk;` | `NVIC->ICPR[0] = (1UL << 6);` |

- 比喻：PR = 門口的門鈴燈；NVIC pending = 櫃台待辦單；燈亮著 NVIC 就一直記
- EXTI 只要 PR = 1（且 IMR = 1）就一直舉手 → 只清 NVIC pending 沒用，會馬上又被記上
- 開 ISER 前的順序：清 EXTI PR → 清 NVIC pending（ICPR）→ 開 ISER；否則殘留的 pending 會在開閘瞬間觸發一次假中斷
- `ISER`、`ICER`、`ISPR`、`ICPR` 都是寫 1 有效、寫 0 無作用 → 直接用 `=`，不用讀改寫

### [筆記] 2026-12-02 23:05

【筆記】CMSIS 定義在哪找：周邊在 stm32f103xb.h、核心在 core_cm3.h
**NVIC、SCB、SysTick 屬於 Cortex-M3 核心，定義在 core_cm3.h；ST 周邊和 IRQ 編號在 stm32f103xb.h；CubeIDE 按 Ctrl 再點名字就會跳到定義**

| 名稱 | 屬於 | 檔案 |
|---|---|---|
| `RCC`、`GPIOx`、`AFIO`、`EXTI`、`EXTI0_IRQn` | ST 周邊與中斷編號 | `stm32f103xb.h` |
| `NVIC`、`SCB`、`SysTick`、`SCB_AIRCR_*` | ARM 核心 | `core_cm3.h` |

- include 關係：`stm32f1xx.h` → `stm32f103xb.h` → `core_cm3.h`
- CMSIS 沒有 VECTKEY 值的巨集，要自己寫 `0x05FAUL << SCB_AIRCR_VECTKEY_Pos`
- 用 `EXTI0_IRQn`（= 6）取代魔術數字

| 陣列 | 型態 | 一個元素裝幾個 IRQ | IRQ n 的位置 | IRQ 6 |
|---|---|---|---|---|
| `ISER`／`ICER`／`ISPR`／`ICPR` | `uint32_t[8]` | 32（每個 1 bit） | `[n / 32]` 的 bit `n % 32` | `[0]` bit 6 |
| `IP` | `uint8_t[240]` | 1（每個 1 byte） | `[n]` | `[6]` |

- 索引寫錯（例如 `ISER[6]`）不會有任何錯誤，寫入被默默忽略，中斷永遠不會開

### [筆記] 2026-12-03 22:17

【筆記】PRIGROUP 要在 main 設一次，不要放進某個模組的初始化
**PRIGROUP 決定「所有中斷的優先權 byte 怎麼解讀」，是全晶片的規則；放在某個模組裡，其他模組的優先權意義就會被它綁住**

- 例：UART 寫 `IP[USART1_IRQn] = 0x40`（高 4 bit `0100`）

| 當時的 PRIGROUP | 切法 | UART 實際 |
|---|---|---|
| 5 | `01 ║ 00` | 搶佔 1、子 0 |
| 0（重設值） | `0100 ║` | 搶佔 4 |

- 放在 `BSP_EXTI0_Init()` 的後果：
  - 拿掉按鍵模組 → PRIGROUP 回到 0 → UART 從搶佔 1 默默變搶佔 4，不報錯、只改時序
  - 多個模組都設 PRIGROUP → 誰最後初始化誰算數，呼叫順序一換意義就變
- 正確：在 `main()` 裡 `Clock_Init()` 之後、所有 BSP 初始化之前設一次；各模組只設自己的優先權 byte

### [筆記] 2026-12-03 22:18

【筆記】NVIC_ISER 用 = 不用 |=：避免寫回舊狀態
**ISER 寫 0 沒有作用，所以直接寫；用 |= 會把讀到的舊狀態寫回去，可能蓋掉中間被別人關掉的中斷**

| 時間 | 誰 | 動作 | IRQ 7 |
|---|---|---|---|
| 1 | main | 讀 `ISER[0]`，bit 7 = 1 | 開 |
| 2 | ISR | 寫 `ICER[0]` 關 IRQ 7 | 關 |
| 3 | main | OR bit 6 後寫回舊值，bit 7 = 1 | 又被打開 |

- `=` 只寫自己的 bit，其他 bit 寫 0 無作用 → 不需要讀、也不會蓋掉別人的改變
- ARM 把開／關拆成 `ISER`／`ICER`、設／清 pending 拆成 `ISPR`／`ICPR`，就是為了不用讀改寫
- 同類：`EXTI_PR`、`GPIOx_BSRR`
- 寫法：`NVIC->ISER[EXTI0_IRQn >> 5] = (1UL << (EXTI0_IRQn & 0x1FUL));`

### [筆記] 2026-12-03 22:28

【筆記】什麼時候可以用 = 直接寫暫存器
**= 會把整個暫存器寫成右邊的值，沒設的 bit 全部寫 0；只有「寫 0 無作用」或「整個暫存器都歸你管」時才能用**

| 情況 | 可以用 `=` 的原因 | 例子 |
|---|---|---|
| 寫 0 無作用 | 其他 bit 寫 0 不會發生事 | `NVIC->ISER`、`NVIC->ICPR`、`EXTI->PR`、`GPIOx->BSRR` |
| 整個暫存器歸你管 | 本來就要決定每個 bit | `SysTick->CTRL`、`SysTick->LOAD`、`SysTick->VAL` |

| 一般 rw、裡面有別人的設定 | 用 `=` 的後果 |
|---|---|
| `RCC->APB2ENR` | GPIO 時脈被關掉 |
| `AFIO->EXTICR[0]` | EXTI1～3 來源被改回 PA |
| `EXTI->IMR`、`EXTI->FTSR` | 其他 line 被關掉 |
| `GPIOC->CRH` | 其他腳位模式被改掉 |

- 判斷：手冊寫「寫 0 無作用」「rc_w1」「w1s」→ 可用 `=`；一般 rw 且有別人的 bit → `\|=`、`&= ~`、先清欄位再填值
- 自問：這個暫存器裡有沒有我不該碰的 bit？

### [解法] 2026-12-06 23:00

【解法】EXTI 第四步：設定 NVIC（分組、優先權、清 pending、開閘門）
**PRIGROUP 在 main 設一次；EXTI0 的優先權 byte 寫高 4 bit；先清 NVIC pending 再開 ISER**

- 為什麼：EXTI 已經會舉手，但 NVIC 的閘門預設關閉，CPU 不會被打斷；NVIC 也決定誰能打斷誰

| 暫存器 | 欄位（bit） | 設定值 | 代表什麼 | 為什麼選這個值 |
|---|---|---|---|---|
| `SCB->AIRCR` | VECTKEY（31:16） | 寫 `0x05FA` | 鑰匙 | 不寫鑰匙整次寫入被忽略 |
| `SCB->AIRCR` | PRIGROUP（10:8） | `101`（5） | 搶佔 2 bit、子 2 bit | 兩種都有 4 級，較平衡 |
| `NVIC->IP[EXTI0_IRQn]` | 優先權（7:4） | `1000`（`0x80`） | 搶佔 2、子 0 | UART > 按鍵 > SysTick（搶佔 3） |
| `NVIC->ICPR[0]` | bit 6 | 寫 `1` | 清 IRQ 6 的 NVIC pending | 防止殘留 pending 一開閘就觸發 |
| `NVIC->ISER[0]` | bit 6 | 寫 `1` | 開 IRQ 6 的閘門 | 寫 0 無作用 → 用 `=` |

- 預期值＝實測值：`SCB_AIRCR` = `0xFA050500`（讀出鑰匙是 `0xFA05`）、`NVIC_IPR1` = `0x00800000`、`NVIC_ISER0` = `0x40`、`SCB_SHPR3` = `0xF0000000`
- 讀 `ISER` 和 `ICER` 都會得到「目前開著的 IRQ」（都是 `0x40`）
- 為什麼是這個順序：
  - PRIGROUP 最先（main 裡 `Clock_Init()` 之後、所有 BSP 之前）：優先權 byte 的意義取決於它
  - 優先權在開閘之前：開了才設，中間那段用的是重設值 0（最高）
  - 清 EXTI PR → 清 NVIC pending → 開 ISER：EXTI 還在舉手的話，NVIC pending 清了又會被設回去

```c
// main.c
static void NVIC_PriorityGroup_Init(void)
{
    SCB->AIRCR = (SCB->AIRCR & ~(SCB_AIRCR_VECTKEYSTAT_Msk | SCB_AIRCR_PRIGROUP_Msk))
               | (0x5FAUL << SCB_AIRCR_VECTKEY_Pos) | (5UL << SCB_AIRCR_PRIGROUP_Pos);
}

// bsp_exti.c，BSP_EXTI0_Init() 開完 IMR 之後
NVIC->IP[EXTI0_IRQn]              = 0x8UL << 4U;              // 搶佔 2、子 0
NVIC->ICPR[EXTI0_IRQn >> 5U]      = 1UL << EXTI0_IRQn;        // 清 NVIC pending
NVIC->ISER[EXTI0_IRQn >> 5U]      = 1UL << EXTI0_IRQn;        // 開閘門
```

### [筆記] 2026-12-06 23:01

【筆記】Debug 視窗的 <signal handler called>：硬體進中斷的痕跡
**進中斷時硬體自動把 8 個暫存器推進堆疊，並把 LR 設成 EXC_RETURN（0xFFFFFFF9），GDB 認得它所以顯示 <signal handler called>**

- 在 ISR 裡停下時的 call stack（由下往上讀）：

```text
EXTI0_IRQHandler() at bsp_exti.c:47     ← 目前位置
<signal handler called> at 0xfffffff9   ← 硬體進中斷
main() at main.c:87                     ← main 被打斷的位置
```

- 硬體自動推進堆疊的 8 個暫存器：R0～R3、R12、LR、PC、xPSR（存好返回後從哪繼續）
- `0xFFFFFFF9` = EXC_RETURN：返回 Thread 模式、使用 MSP
- 所以 ISR 用一般 C 函式寫就能正確返回；推堆疊要時間（Cortex-M3 約 12 個週期），是中斷延遲的一部分

### [筆記] 2026-12-06 23:01

【筆記】實測：按鍵直接接 EXTI 計數，一次按壓會觸發幾十到上百次
**機械彈跳在 1→0 的瞬間產生大量下降緣，ISR 每個都抓得到；按 10 下計數 675 次**

| 第幾次 | 這次加了 |
|---|---|
| 1～4 | 26、55、52、74 |
| 5～6 | 1、11 |
| 7～10 | 177、80、110、89 |

- 彈跳次數完全不固定（1～177）→ EXTI 不能直接拿來數按鍵
- 按住不放不會增加：FTSR 只在 1→0 的瞬間觸發，持續 0 沒有邊緣
- LED 照常閃：ISR 只有兩行，主迴圈幾乎不受影響
- 停在 ISR 裡時 SFRs 不會自動刷新，要按 RD 才是當下的值；「尺寸：32」是 32 bit，不是值

### [解法] 2026-12-06 23:21

【解法】故意不清 EXTI_PR：ISR 無限重入，主迴圈和低優先權中斷被餓死
**EXTI 只要 PR = 1 就一直對 NVIC 舉手；進 ISR 時硬體清掉的 NVIC pending 馬上又被設回去，返回時立刻再進 ISR，永遠出不來**

- 做法：把 `EXTI0_IRQHandler` 裡的 `EXTI->PR = EXTI_PR_PR0_Msk;` 註解掉，按一下按鍵
- 實測現象：

| 觀察 | 結果 |
|---|---|
| `g_exti0_count` | 持續暴增（每秒數百萬次，滿了繞回 0） |
| LED（主迴圈每 500 ms 切換） | 不再閃 |
| 暫停位置 | 每次都在 ISR 裡（`g_exti0_count++`） |
| call stack 底層 | 每次都是同一個位置（`Button_Debounce_Update()` → `main()`），main 再也沒回去過 |
| `EXTI_PR` | 一直是 `0x1` |
| SysTick（搶佔 3） | 不會執行，tick 凍結 |

- 連鎖過程：

| 順序 | 事件 | EXTI PR | NVIC pending |
|---|---|---|---|
| 1 | 下降緣 | 1 | 1 |
| 2 | 進 ISR，硬體清 NVIC pending | 1 | 0 |
| 3 | PR 還是 1 → EXTI 一直舉手 | 1 | 1 |
| 4 | 返回時 EXTI0 還在等、比 main 高 → 直接再進 ISR（tail-chaining） | 1 | 0→1 |

- 影響範圍：main 停住；搶佔數字 ≥ 自己的中斷排隊永遠排輸；搶佔數字更小的中斷還能跑 → 系統「半死不活」
- 認出它：暫停永遠在同一個 ISR、main 位置不變、pending flag 一直是 1、低優先權中斷全停
- 正確：ISR 開頭清 PR（`EXTI->PR = EXTI_PR_PR0_Msk;`）
- SysTick 不是被「插隊」：是每次 ISR 返回時 NVIC 比較兩個 pending，搶佔 2 贏 3，SysTick 永遠排輸

### [筆記] 2026-12-06 23:21

【筆記】tail-chaining（尾鏈）：ISR 返回時還有中斷在等，就直接進下一個
**Cortex-M3 在 ISR 結束時若有優先權夠高的 pending，不恢復 main 的暫存器，直接跳進下一個 ISR**

- 正常：進 ISR 推 8 個暫存器 → ISR → 返回時彈出 8 個暫存器 → 回到 main
- 尾鏈：ISR A 結束 → 發現 B 在等 → 省略「彈出再推入」→ 直接進 B（約 6 個週期，比完整進出快）
- 好處：連續中斷時延遲較小
- 副作用：不清 pending flag 時，main 連一條指令都跑不到（見「故意不清 EXTI_PR」）

### [筆記] 2026-12-07 22:53

【筆記】g_exti0_count++ 不是一次完成：讀、改、寫三步
**一行 C 的 ++ 會編譯成 ldr / adds / str，任兩條指令之間都可能被中斷打斷**

```text
ldr  r3, [pc, #20]   ; 取得變數位址 0x2000001c
ldr  r3, [r3, #0]    ; 讀：RAM → r3
adds r3, #1          ; 改：r3 + 1
ldr  r2, [pc, #12]   ; 再取位址
str  r3, [r2, #0]    ; 寫：r3 → RAM
```

- 看組合語言：除錯暫停時開 Disassembly；或打開 `Debug/<專案名>.list` 搜尋函式名稱（不用除錯）
- 在 ISR 裡 ++ 是安全的：main 不會打斷 ISR
- 危險的是 main 也改同一個變數。例：main 想取走次數並歸零

| 時間 | 誰 | 動作 | count | n |
|---|---|---|---|---|
| 1 | main | `n = count;` | 5 | 5 |
| 2 | ISR | `count++` | 6 | 5 |
| 3 | main | `count = 0;` | 0 | 5 |

- 第 6 次被歸零蓋掉，永遠消失 → 競爭條件（race condition）

### [問題] 2026-12-07 22:54

【問題】以為 volatile 只保證讀、不保證寫，所以解決不了競爭
**volatile 讀和寫都保證會真的存取記憶體；它不保證的是「一連串存取中間不被打斷」（原子性）**

- 錯在哪：結論「volatile 解決不了競爭」對，理由「只保證讀」錯

| volatile 保證 | volatile 不保證 |
|---|---|
| 每次讀都真的去記憶體讀 | 讀→改→寫中間不被中斷 |
| 每次寫都真的寫回記憶體 | 兩行程式之間不被中斷 |

- 競爭的例子中每次讀寫都有真的到 RAM，volatile 已經盡責；問題是中斷插在兩次存取之間
- 解法要靠原子性：讓那一小段不能被打斷（臨界區）

### [筆記] 2026-12-07 23:18

【筆記】PRIMASK 與 __disable_irq()／__enable_irq()：臨界區
**PRIMASK = 1 擋住所有可設定優先權的例外（只剩 Reset、NMI、HardFault）；CMSIS 用 cpsid i／cpsie i 設定它**

- PM0056 位置：The Cortex-M3 processor → Programmers model → Core registers → Exception mask registers → Priority mask register；指令在 instruction set → Miscellaneous instructions → CPS

| 例外 | 優先權 | PRIMASK = 1 |
|---|---|---|
| Reset、NMI、HardFault | 固定（-3、-2、-1） | 擋不住 |
| 所有 IRQ、SysTick、SVCall、PendSV… | 可設定 | 全部擋住（設多高都沒用） |

```c
// cmsis_gcc.h（GCC 用這份；cmsis_armcc.h 是 Keil 的）
__STATIC_FORCEINLINE void __disable_irq(void) { __ASM volatile ("cpsid i" : : : "memory"); }
__STATIC_FORCEINLINE void __enable_irq(void)  { __ASM volatile ("cpsie i" : : : "memory"); }
```

- `"memory"`：編譯器屏障，不准把記憶體讀寫搬過這條指令，否則臨界區可能失效
- `cmsis_compiler.h` 依編譯器選檔：`__GNUC__` → `cmsis_gcc.h`
- 臨界區裡發生邊緣：PR = 1、NVIC pending = 1，開中斷後立刻進 ISR → 延後不遺失；但發生兩次以上會合併成一次 → 遺失
- 要短的理由：所有中斷一起延後（優先權無效）；同來源多次合併遺失（SysTick 少算）；周邊緩衝溢位（UART overrun）
- 原則：只包住真正需要原子性的幾行，不在裡面呼叫慢函式或等待

### [解法] 2026-12-16 22:39

【解法】ISR 與主迴圈共享計數：用臨界區做「取出並歸零」
**共享變數設成 static volatile、只開放存取函式；在臨界區裡把值複製到區域變數並歸零，開中斷後才 return 區域變數**

```c
static volatile uint32_t s_exti0_count = 0U;   // 只有本檔能碰：ISR 加、TakeCount 取

void EXTI0_IRQHandler(void)
{
    EXTI->PR = EXTI_PR_PR0_Msk;
    s_exti0_count++;
}

uint32_t BSP_EXTI0_TakeCount(void)
{
    uint32_t count;            // 自己的副本，ISR 碰不到
    __disable_irq();
    count = s_exti0_count;     // 讀出
    s_exti0_count = 0U;        // 歸零（和讀出一起受保護）
    __enable_irq();
    return count;              // 中斷已開，但 count 不受影響
}
```

| 設計 | 理由 |
|---|---|
| 變數 `static` | main 只能透過 TakeCount 存取，不會自己寫出有競爭的讀改寫（封裝） |
| 變數 `volatile` | 每次都真的讀寫 RAM，不用暫存器副本 |
| 複製到區域變數再 return | 區域變數在自己的堆疊上，ISR 改不到；可以先開中斷再回傳 |
| 臨界區只包讀出＋歸零 | 越短越好，其他中斷才不會被延後 |

- `CPSID i` 是組合語言，C 裡要寫 `__disable_irq();`；直接寫會被當成型態名稱而編譯錯誤
- `return` 寫在 `__enable_irq()` 之前 → 函式提前結束，中斷永遠關著

### [解法] 2026-12-16 22:39

【解法】實驗：故意拉長空窗，比較有無臨界區的對帳結果
**沒有臨界區時 ISR 的 ++ 落進「讀出～歸零」空窗被蓋掉，1636 次只拿到 1 次；加了臨界區對帳完全成立**

- 方法：ISR 另外加一個永不歸零的 `s_exti0_total`；TakeCount 的讀出和歸零之間加約 15 ms 延遲；main 每圈 `s_taken_total += BSP_EXTI0_TakeCount();`
- 對帳公式：`s_exti0_total = s_taken_total + s_exti0_count`

| 版本 | total | taken | count | 遺失 |
|---|---|---|---|---|
| A：無臨界區 | 1636 | 1 | 0 | 1635 |
| B：有臨界區 | 21 | 21 | 0 | 0 |

- A：main 幾乎全程待在空窗裡，彈跳的 ++ 幾乎都被歸零蓋掉 → 競爭條件
- B：ISR 只能在臨界區外執行 → 不遺失；但 15 ms 內的多次邊緣被 PR 合併成一次 → 次數變少（不是去彈跳）
- B 的副作用：LED 幾乎不動。每圈關中斷 15 ms，SysTick 十幾次合併成一次 → tick 慢約 15 倍，500 ms 變成 7～8 秒
- 結論：臨界區必要，但要短；長臨界區會讓所有中斷延後、同來源事件合併遺失、系統時間變慢
- 平常競爭很難重現（空窗只有幾條指令），所以要靠設計避免，不能靠測試發現

### [筆記] 2026-12-16 22:56

【筆記】PRIMASK：一次管全部中斷的 1-bit 開關
**PRIMASK 是 CPU 核心的特殊暫存器（沒有記憶體位址）；0 = 接受中斷（預設），1 = 擋住所有可設定優先權的例外**

| 開關 | 範圍 | 位置 |
|---|---|---|
| `EXTI->IMR` bit 0 | 只管 EXTI line 0 | ST 周邊，有位址 |
| `NVIC->ISER[0]` bit 6 | 只管 IRQ 6 | NVIC，有位址 |
| PRIMASK | 全部（Reset、NMI、HardFault 除外） | CPU 核心，無位址，只能用專用指令 |

- 比喻：櫃台「暫停服務」牌子；門鈴照響（PR、NVIC pending 照記），櫃員不起身，不管 VIP 等級
- PRIMASK = 1 期間的中斷：延後不遺失；同來源多次合併成一次 → 多的遺失

| 函式 | 作用 | 指令 | PRIMASK |
|---|---|---|---|
| `__disable_irq()` | 一律關 | `cpsid i` | → 1 |
| `__enable_irq()` | 一律開 | `cpsie i` | → 0 |
| `__get_PRIMASK()` | 讀目前狀態 | `mrs` | 不變 |
| `__set_PRIMASK(x)` | 設回 x | `msr` | → x |

- `__enable_irq()` 不管之前狀態一律打開 → 在別人的臨界區裡被呼叫會提前拆掉保護
- 可巢狀的寫法：進來 `primask = __get_PRIMASK();` → `__disable_irq();` → 保護區 → `__set_PRIMASK(primask);`（恢復原狀，不是一律打開）
- debugger：Registers 視窗的核心暫存器裡有 `primask`
- 實測：一般呼叫 PRIMASK 0 → 1 → 0；外層 __disable_irq() 包住呼叫後仍為 1

### [解法] 2026-12-16 23:14

【解法】可巢狀的臨界區：先記 PRIMASK、再關中斷、最後還原
**進來時用 __get_PRIMASK() 記住原狀態，__disable_irq() 確保關中斷，離開時 __set_PRIMASK() 恢復原狀，不用 __enable_irq()**

```c
uint32_t BSP_EXTI0_TakeCount(void)
{
    uint32_t count;
    uint32_t primask = __get_PRIMASK();   // 先記：原本 0 或 1
    __disable_irq();                      // 再關：不管原本怎樣都變 1
    count = s_exti0_count;
    s_exti0_count = 0U;
    __set_PRIMASK(primask);               // 恢復原狀
    return count;
}
```

| 呼叫時狀態 | 記到的 primask | 離開時 |
|---|---|---|
| 一般（中斷開著） | 0 | 開 |
| 外層已 `__disable_irq()` | 1 | 關（外層保護不被破壞） |

- 為什麼不先 `__enable_irq()` 再 `__set_PRIMASK()`：外層原本關著時，中間會開出空檔讓 ISR 進來，外層保護被打破；`__set_PRIMASK()` 本身就會設成 0 或 1，不需要 enable
- 為什麼先記再關：反過來會永遠記到 1 → 還原成 1 → 中斷再也打不開
- 用詞：臨界區說「進入／離開」，中斷說「開／關」；不要說「開啟臨界區」（容易和開中斷混淆）
- 驗證：Registers 視窗看 `primask`；外層包 `__disable_irq()` 呼叫後 primask 仍為 1

### [待學] 2026-12-17 22:08

【待學】CubeIDE Live Expressions 開不起來：之後有空再查除錯設定（目前用 Expressions + Suspend 代替）

### [筆記] 2026-12-17 22:09

【筆記】實測按鍵彈跳：按下約 8 ms、放開約 7 ms，兩段都有下降緣
**一次按放共 67 個下降緣（按下 29、放開 38）；FTSR 是「有 1→0 就觸發」，放開的彈跳也會觸發 EXTI**

- 量測：LA1010 接 PB0 與 GND，3.3V CMOS（Vth 1.65 V），20 MSa @ 10 MHz，2 秒，CH 下降緣觸發
- 數邊緣：KingstVIS 右側「脈衝計數」選下降緣、範圍用標尺 A1–A2；脈寬：滑鼠停在脈衝上看「測量」

| | 按下 | 放開 |
|---|---|---|
| 彈跳時間 | 7.78 ms | 7.12 ms |
| 下降緣 | 29 | 38 |

- 放開時接點分離又碰回 → 1→0→1→0 → 也是下降緣 → 只設 FTSR 也會在放開時計數
- ISR 次數 ≤ 下降緣數：PR 設 1 到 ISR 清 PR 之間（< 1 µs）再來的下降緣會合併；清掉之後的不會遺失
- 去彈跳 20 ms：實測約 8 ms 的 2.5 倍餘裕（型號、老化、溫度、力道會變）；常見 10～50 ms，太長會覺得按鍵遲鈍
- 之前按 10 下每下 +1～177：是按下＋放開兩段彈跳的總和

### [筆記] 2026-12-17 22:42

【筆記】按鍵用 EXTI 還是輪詢：五個面向比較
**輪詢簡單、去彈跳容易；EXTI 能把睡眠的 CPU 叫醒、沒按時零負擔；實務上常用 EXTI 喚醒、醒來後去彈跳**

| 面向 | 較好 | 理由 |
|---|---|---|
| 去彈跳 | 輪詢 | 隔一段時間才讀，中間的彈跳自然被忽略；EXTI 每個彈跳邊緣都進 ISR（實測一次按放 67 個下降緣） |
| CPU 負擔 | EXTI（有條件） | 沒按時零負擔；但按的瞬間彈跳會連續觸發幾十次 ISR；輪詢每 1 ms 讀一次其實也很輕 |
| 反應時間 | EXTI（有條件） | 邊緣到 ISR 是微秒級；但要去彈跳時兩者都要等 20 ms，差距幾乎消失 |
| 睡眠喚醒 | **EXTI** | CPU 睡著時不執行程式，輪詢不可能發現按鍵；EXTI 是硬體偵測，可以叫醒 CPU → 電池產品用 EXTI 的主因 |
| 程式複雜度 | 輪詢 | EXTI 還要顧優先權、共享變數、臨界區、PR 清除 |

- 面試回答：「沒有低功耗需求就用輪詢加狀態機，簡單可靠；要睡眠省電就用 EXTI 喚醒，醒來後再用時間確認去彈跳」

### [解法] 2026-12-17 22:45

【解法】用 EXTI 做按鍵去彈跳的分工設計
**ISR 只記時間、設旗標、遮住自己的 line；主迴圈用 SysTick 判斷 20 ms、讀腳位確認、清 pending 後重新開 IMR**

| 工作 | 誰 | 怎麼做 |
|---|---|---|
| 發現可能按下 | 硬體＋ISR | 下降緣觸發 EXTI0 |
| 記時間 | ISR | `s_press_tick = BSP_SysTick_GetTick();`，旗標設「待確認」 |
| 彈跳期間不進中斷 | ISR | 先 `EXTI->IMR &= ~EXTI_IMR_MR0_Msk;` 遮住，再清 PR（PR 此時非必要但保留：通則、成本低、除錯單純） |
| 判斷 20 ms | 主迴圈 | 待確認且 `now - s_press_tick >= 20` |
| 確認 | 主迴圈 | 讀 PB0：仍為 0 → 有效按壓；已為 1 → 雜訊或放開彈跳，丟棄 |
| 重新接收 | 主迴圈 | 清 EXTI_PR → 清 NVIC pending → 開 IMR → 清旗標 |

- 為什麼 ISR 不能等 20 ms：EXTI0（搶佔 2）在跑時 SysTick（搶佔 3）進不來 → tick 不動 → 永遠等不到 → 卡死；就算不卡死，main 和同級以下中斷也全停 20 ms
- 為什麼不用 PRIMASK 擋彈跳：全部中斷都被關，SysTick 也停 → 主迴圈等不到 20 ms；只遮自己的 line（IMR）或 IRQ（ICER）
- 為什麼重開前要清 pending：遮住期間的彈跳可能留下 pending，直接開 IMR 會馬上觸發一次假的按壓（同初始化「清 PR → 開 IMR」）
- 附帶好處：放開的彈跳也會觸發，但 20 ms 後讀到 1 → 被確認步驟濾掉

### [待學] 2026-12-17 22:45

【待學】實作 EXTI 去彈跳（bsp_exti.c 加上記時間、遮 IMR、主迴圈確認與重開）：必學只要求能比較與說明設計，有空再實作並用 LA1010 驗證

### [筆記] 2026-12-17 22:48

【筆記】去彈跳 ISR 裡為什麼還要清 PR：IMR 遮住後 EXTI 就不舉手
**EXTI 舉手的條件是 PR = 1 且 IMR = 1；IMR 遮住後不清 PR 也不會無限重入，但仍建議清，且要先遮 IMR 再清 PR**

| 情況 | PR | IMR | 舉手 | 結果 |
|---|---|---|---|---|
| 故意不清 PR 實驗 | 1 | 1 | 是 | 無限重入 |
| 去彈跳：遮 IMR、不清 PR | 1 | 0 | 否 | 不重入 |

- 功能上非必要：IMR = 0 就不舉手，且主迴圈重開 IMR 前一定會清 PR
- 仍建議保留：「ISR 先清自己的旗標」是通則，改設計時不會掉進無限重入；只要一條指令；除錯時 PR = 1 就代表遮住後又有新邊緣
- 順序：先遮 IMR 再清 PR。反過來的話，兩行之間來的彈跳會讓 NVIC 再記一次 pending → 返回後多進一次 ISR，記下的時間被改掉
- 原則同初始化：先關掉會造成問題的路，再清理殘留
