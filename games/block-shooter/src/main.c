#include <stdio.h>
#include <string.h>
#include <conio.h>
#include <gigatron/libc.h>
#include <gigatron/sys.h>
#include <gigatron/console.h>
#include <gigatron/kbget.h>
#include <gigatron/sound.h>

#define WIDTH 160
#define HEIGHT 120
#define GRID_SIZE 10  // 网格大小，与背景绘制保持一致
#define MAX_SCROLL 170  // 最大滚动值，设置为250

/* 按键定义 */
#define KEY_LEFT  buttonLeft
#define KEY_RIGHT buttonRight
#define KEY_UP    buttonUp
#define KEY_DOWN  buttonDown
#define KEY_A     buttonA
#define KEY_B     buttonB
#define KEY_START buttonStart
#define KEY_SELECT buttonSelect

typedef struct {
    int screen_x, screen_y; // 精灵在屏幕上的相对位置（不受滚动影响）
    int x, y;       // 精灵在显存中的真实位置（受滚动影响）
    int w, h;       // 精灵的宽度和高度
    int color;      // 精灵的颜色
    int init_x, init_y; // 精灵的初始位置
    int width_units;  // 宽度单位数（1-4，每个单位6像素）
    int height_units; // 高度单位数（1-4，每个单位6像素）
} Sprite;

/* 子弹结构体 */
typedef struct {
    Sprite sprite;          // 子弹精灵
    int dx, dy;            // 子弹移动方向和速度
    int active;            // 子弹是否活跃
} Bullet;

#define MAX_BULLETS 50     // 最大子弹数量
static Bullet bullets[MAX_BULLETS];  // 子弹数组
static byte last_shot_time_A = 0;    // A键上次发射时间
static byte last_shot_time_B = 0;    // B键上次发射时间
static byte shot_cooldown_A = 30;    // A键发射冷却时间
static byte shot_cooldown_B = 30;    // B键发射冷却时间
static byte rapid_fire_cooldown = 15; // 连发冷却时间（半秒减半）

/* 精灵位置变量 */
static Sprite playerSprite;
static Sprite prevPlayerSprite;

static byte frame_counter = 0; // 添加帧计数器
static int scrollX = 0; // 水平滚动偏移量
static int scrollDirection = 0; // 滚动方向：-1向左，0不滚动，1向右
static byte *ShiftControl = (byte*)0x0101; // ShiftControl 寄存器地址

void bg()
{
	int i, j;
	clrscr();
	
	// 填充整个显存区域（x=0到250），确保所有可能的滚动位置都有背景
	for (j = 0; j <= MAX_SCROLL; j += GRID_SIZE) {
		// 填充蓝色背景
		SYS_Fill(makew(8, j), 0x10, makew(120, GRID_SIZE));
		
		// 绘制水平网格线
		for (i = 0; i < 120; i += GRID_SIZE) {
			SYS_Fill(makew(8+i, j), 0x20, makew(1, GRID_SIZE));
		}
	}
	
	// 绘制垂直线（覆盖整个显存区域）
	for (i = 0; i <= MAX_SCROLL; i += GRID_SIZE) {
		SYS_Fill(makew(8, i), 0x30, makew(120, 1));
	}
	
	// 设置ShiftControl寄存器初始值
	*ShiftControl = 0;
}


/* 初始化精灵 */
static void init_sprite(Sprite *sprite, int x, int y, int w, int h, int color)
{
	sprite->screen_x = x;  // 屏幕相对位置
	sprite->screen_y = y;  // 屏幕相对位置
	sprite->x = x;         // 真实位置（初始时与屏幕位置相同）
	sprite->y = y;         // 真实位置（初始时与屏幕位置相同）
	sprite->init_x = x;
	sprite->init_y = y;
	sprite->w = w;
	sprite->h = h;
	sprite->color = color;
	sprite->width_units = 1;  // 默认宽度单位数为1
	sprite->height_units = 1; // 默认高度单位数为1
}

/* 将屏幕相对坐标转换为显存真实坐标 */
static void screen_to_real_coords(Sprite *sprite)
{
	// 真实X坐标 = 屏幕X坐标 + 滚动偏移量
	sprite->x = sprite->screen_x + (scrollX % GRID_SIZE);
	
	// 如果真实X坐标超出显存范围，进行循环处理
	if (sprite->x < 0) sprite->x += MAX_SCROLL + 1;
	if (sprite->x > MAX_SCROLL) sprite->x -= MAX_SCROLL + 1;
	
	// Y坐标不受水平滚动影响
	sprite->y = sprite->screen_y;
}

/* 恢复精灵位置的背景 - 使用blit恢复变化的区域，只恢复更改部分，使用真实坐标 */
static void restore_sprite_background(Sprite *prev, Sprite *current, int use_simple_restore)
{
    // 如果精灵位置和尺寸都没有改变，则不需要恢复
    if (prev->x == current->x && prev->y == current->y &&
        prev->w == current->w && prev->h == current->h) {
        return;
    }

    // 如果指定使用简单恢复，或者精灵跨越显存边界，则使用简单恢复方法
    int prev_right = prev->x + prev->w;
    int current_right = current->x + current->w;
    
    if (use_simple_restore || prev_right > MAX_SCROLL || current_right > MAX_SCROLL) {
        // 恢复完整的旧精灵区域
        if (prev_right <= MAX_SCROLL) {
            // 旧精灵完全在显存范围内
            SYS_Blit(makew(8+prev->y, prev->x), makew(8+(prev->y%10), prev->x%10), makew(prev->h, prev->w));
        } else {
            // 旧精灵跨越边界，分两部分恢复
            int left_width = MAX_SCROLL - prev->x;
            int right_width = prev_right - MAX_SCROLL;
            
            // 恢复左半部分
            SYS_Blit(makew(8+prev->y, prev->x), makew(8+(prev->y%10), prev->x%10), makew(prev->h, left_width));
            // 恢复右半部分（从0开始）
            SYS_Blit(makew(8+prev->y, 0), makew(8+(prev->y%10), 0), makew(prev->h, right_width));
        }
        return;
    }

    // 旧矩形 (prev->x, prev->y, prev->w, prev->h)
    // 新矩形 (current->x, current->y, current->w, current->h)

    // 计算交集
    int ix = (prev->x > current->x) ? prev->x : current->x;
    int iy = (prev->y > current->y) ? prev->y : current->y;
    int ir = ((prev->x + prev->w) < (current->x + current->w)) ? (prev->x + prev->w) : (current->x + current->w);
    int ib = ((prev->y + prev->h) < (current->y + current->h)) ? (prev->y + prev->h) : (current->y + current->h);

    int iw = (ir > ix) ? (ir - ix) : 0;
    int ih = (ib > iy) ? (ib - iy) : 0;

    // 恢复旧矩形中不与新矩形重叠的部分
    // 顶部条带
    if (iy > prev->y) {
        SYS_Blit(makew(8+prev->y, prev->x), makew(8+(prev->y%10), prev->x%10), makew(iy - prev->y, prev->w));
    }
    // 底部条带
    if (ib < prev->y + prev->h) {
        SYS_Blit(makew(8+ib, prev->x), makew(8+(ib%10), prev->x%10), makew((prev->y + prev->h) - ib, prev->w));
    }
    // 左侧条带 (在交集高度范围内)
    if (ix > prev->x) {
        SYS_Blit(makew(8+iy, prev->x), makew(8+(iy%10), prev->x%10), makew(ih, ix - prev->x));
    }
    // 右侧条带 (在交集高度范围内)
    if (ir < prev->x + prev->w) {
        SYS_Blit(makew(8+iy, ir), makew(8+(iy%10), ir%10), makew(ih, (prev->x + prev->w) - ir));
    }
}

/* 绘制精灵 - 使用精灵指令，支持多个精灵拼接，使用真实坐标 */
static void draw_sprite(Sprite *sprite)
{
	// 创建6x6精灵数据，37个元素，最后一个为十进制的250
	static char sprite_data[37];
	int i;
	for (i = 0; i < 36; i++) {
		sprite_data[i] = sprite->color;
	}
	sprite_data[36] = 250; // 最后一个元素设置为十进制的250
	
	// 根据精灵的宽度和高度单位数绘制精灵矩阵
	int row, col;
	for (row = 0; row < sprite->height_units; row++) {
		for (col = 0; col < sprite->width_units; col++) {
			// 计算每个精灵的位置，使用真实坐标
			unsigned int addr = makew(8+sprite->y + row*6, sprite->x + col*6);
			SYS_Sprite6(sprite_data, (void*)addr);
		}
	}
}

/* 初始化子弹系统 */
static void init_bullets()
{
    int i;
    for (i = 0; i < MAX_BULLETS; i++) {
        bullets[i].active = 0;
        bullets[i].sprite.w = 6;  // 子弹大小与方块相同
        bullets[i].sprite.h = 6;
        bullets[i].sprite.width_units = 1;
        bullets[i].sprite.height_units = 1;
        bullets[i].sprite.color = 0x3F;  // 默认颜色，发射时会更新为方块颜色
    }
}

/* 发射子弹 */
static void shoot_bullets(int direction)
{
    int i;
    
    // 根据方向发射子弹
    if (direction == 0) {  // A键：左右发射
		sound_set_timer(1);
		sound_on(1, 2000, 63, 1);
        // 左侧子弹
        for (i = 0; i < MAX_BULLETS; i++) {
            if (!bullets[i].active) {
                bullets[i].active = 1;
                bullets[i].sprite.screen_x = playerSprite.screen_x - 6;
                bullets[i].sprite.screen_y = playerSprite.screen_y;
                bullets[i].dx = -10;  // 每帧10像素
                bullets[i].dy = 0;
                bullets[i].sprite.color = playerSprite.color;
                screen_to_real_coords(&bullets[i].sprite);
                break;
            }
        }
        
        // 右侧子弹
        for (i = 0; i < MAX_BULLETS; i++) {
            if (!bullets[i].active) {
                bullets[i].active = 1;
                bullets[i].sprite.screen_x = playerSprite.screen_x + playerSprite.w;
                bullets[i].sprite.screen_y = playerSprite.screen_y;
                bullets[i].dx = 10;   // 每帧10像素
                bullets[i].dy = 0;
                bullets[i].sprite.color = playerSprite.color;
                screen_to_real_coords(&bullets[i].sprite);
                break;
            }
        }
    } else if (direction == 1) {  // B键：上下发射
		sound_set_timer(1);
		sound_on(1, 2000, 63, 3);
        // 上侧子弹
        for (i = 0; i < MAX_BULLETS; i++) {
            if (!bullets[i].active) {
                bullets[i].active = 1;
                bullets[i].sprite.screen_x = playerSprite.screen_x;
                bullets[i].sprite.screen_y = playerSprite.screen_y - 6;
                bullets[i].dx = 0;
                bullets[i].dy = -10;  // 每帧10像素
                bullets[i].sprite.color = playerSprite.color;
                screen_to_real_coords(&bullets[i].sprite);
                break;
            }
        }
        
        // 下侧子弹
        for (i = 0; i < MAX_BULLETS; i++) {
            if (!bullets[i].active) {
                bullets[i].active = 1;
                bullets[i].sprite.screen_x = playerSprite.screen_x;
                bullets[i].sprite.screen_y = playerSprite.screen_y + playerSprite.h;
                bullets[i].dx = 0;
                bullets[i].dy = 10;   // 每帧10像素
                bullets[i].sprite.color = playerSprite.color;
                screen_to_real_coords(&bullets[i].sprite);
                break;
            }
        }
    }
}

/* 更新子弹位置 */
static void update_bullets()
{
    int i;
    for (i = 0; i < MAX_BULLETS; i++) {
        if (bullets[i].active) {
            // 保存旧位置
            Sprite prev_bullet = bullets[i].sprite;
            
            // 更新屏幕相对位置
            bullets[i].sprite.screen_x += bullets[i].dx;
            bullets[i].sprite.screen_y += bullets[i].dy;
            
            // 转换为真实坐标
            screen_to_real_coords(&bullets[i].sprite);
            
            // 检查边界：子弹接触到屏幕边缘时自动消失
            // 屏幕坐标x=0到159，y=0到119
            if (bullets[i].sprite.screen_x < 0 ||
                bullets[i].sprite.screen_x + bullets[i].sprite.w > WIDTH ||
                bullets[i].sprite.screen_y < 0 ||
                bullets[i].sprite.screen_y + bullets[i].sprite.h > HEIGHT) {
                bullets[i].active = 0;
                // 恢复背景
                restore_sprite_background(&prev_bullet, &bullets[i].sprite, 1);
            } else {
                // 恢复旧位置的背景
                restore_sprite_background(&prev_bullet, &bullets[i].sprite, 0);
            }
        }
    }
}

/* 绘制所有活跃的子弹 */
static void draw_bullets()
{
    int i;
    for (i = 0; i < MAX_BULLETS; i++) {
        if (bullets[i].active) {
            // 检查子弹是否在可见屏幕范围内
            if (bullets[i].sprite.screen_x >= 0 &&
                bullets[i].sprite.screen_x <= WIDTH - bullets[i].sprite.w &&
                bullets[i].sprite.screen_y >= 0 &&
                bullets[i].sprite.screen_y <= HEIGHT - bullets[i].sprite.h) {
                draw_sprite(&bullets[i].sprite);
            }
        }
    }
}

/* 执行按键动作 - 恢复大小调整功能，使用相对屏幕坐标 */
static int execute_key_action(Sprite *sprite)
{
	int need_redraw = 0;
	
	// 简化移动延迟计算
	int move_delay = (sprite->w + sprite->h) / 20;
	if (move_delay < 1) move_delay = 1;
	if (move_delay > 3) move_delay = 3;
	
	// 只有当帧计数器达到移动延迟时才处理移动
	if (frame_counter % move_delay == 0) {
		// 检查每个按键是否被按下
		if(!(buttonState & KEY_LEFT)) {
			if (sprite->screen_x > 10) {
				sprite->screen_x -= 1;  // 更新屏幕相对位置
				need_redraw = 1;
			} else {
				// 如果精灵在左边界，则向左滚动背景
				scrollDirection = -1;
				need_redraw = 1;
				// 屏幕相对位置不变，但真实位置会因滚动而改变
			}
		}
		if(!(buttonState & KEY_RIGHT)) {
			if (sprite->screen_x < 150 - sprite->w) {
				sprite->screen_x += 1;  // 更新屏幕相对位置
				need_redraw = 1;
			} else {
				// 如果精灵在右边界，则向右滚动背景
				scrollDirection = 1;
				need_redraw = 1;
				// 屏幕相对位置不变，但真实位置会因滚动而改变
			}
		}
		if(!(buttonState & KEY_UP)) {
			if (sprite->screen_y > 10) {
				sprite->screen_y -= 1;  // 更新屏幕相对位置
				need_redraw = 1;
			}
		}
		if(!(buttonState & KEY_DOWN)) {
			if (sprite->screen_y < 110 - sprite->h) {
				sprite->screen_y += 1;  // 更新屏幕相对位置
				need_redraw = 1;
			}
		}
	}

	// 如果没有水平方向键按下，停止滚动
	if ((buttonState & KEY_LEFT) && (buttonState & KEY_RIGHT)) {
		scrollDirection = 0;
		need_redraw = 1;
	}
	
	// A键发射左右子弹
	if(!(buttonState & KEY_A)) {
		if (frame_counter - last_shot_time_A >= shot_cooldown_A) {
			shoot_bullets(0);  // 0表示左右发射
			last_shot_time_A = frame_counter;
		}
	}
	
	// B键发射上下子弹
	if(!(buttonState & KEY_B)) {
		if (frame_counter - last_shot_time_B >= shot_cooldown_B) {
			shoot_bullets(1);  // 1表示上下发射
			last_shot_time_B = frame_counter;
		}
	}

	// 如果A键被按下，则使用连发冷却时间，否则恢复默认冷却时间
	if (!(buttonState & KEY_A)) {
		shot_cooldown_A = rapid_fire_cooldown;
	} else {
		shot_cooldown_A = 30; // 恢复默认冷却时间
	}

	// 如果B键被按下，则使用连发冷却时间，否则恢复默认冷却时间
	if (!(buttonState & KEY_B)) {
		shot_cooldown_B = rapid_fire_cooldown;
	} else {
		shot_cooldown_B = 30; // 恢复默认冷却时间
	}
	
	// 颜色调整 - 使用KEY_START键
	if(!(buttonState & KEY_START)) {
		// 改变颜色
		sprite->color = (sprite->color + 1) & 0x3F;
		need_redraw = 1;
	}
	
	// SELECT键不做任何事
	// if(!(buttonState & KEY_SELECT)) {
	// 	// 不执行任何操作
	// }
	
	// 如果需要重绘，将屏幕相对坐标转换为真实坐标
	if (need_redraw) {
		screen_to_real_coords(sprite);
	}
	
	return need_redraw;
}


int main()
{
	int i;
	
	// 预计算screenMemory中每一行的地址高字节
	byte screenMemoryRowHighBytes[HEIGHT];
	for (i=0; i<HEIGHT; i++) {
		screenMemoryRowHighBytes[i] = ((word)screenMemory + i * 256) >> 8;
	}
	
	init_sprite(&playerSprite, WIDTH / 2 - 3, HEIGHT / 2 - 3, 6, 6, 0x3F);
	
	// 初始化子弹系统
	init_bullets();
	sound_reset(0);
	SYS_SetMode(2);
	bg();
	// 初始绘制精灵 - 使用精灵指令
	draw_sprite(&playerSprite);
	prevPlayerSprite = playerSprite;
	videoTop_v5 = HEIGHT;  // Safe no-op on ROMs without videoTop
	videoTop_v5 = 0;  // 显示全部

	while(1) {
		byte nextFrame = frameCount + 1;
		while (frameCount != nextFrame) /**/ ;
		
		frame_counter++; // 更新帧计数器
		
		prevPlayerSprite = playerSprite;
		// 处理按键
		int need_redraw = execute_key_action(&playerSprite);
		
		// 更新子弹位置
		update_bullets();
		
		// 更新累加滚动量，固定速度为1
		if (scrollDirection != 0) {
			scrollX += scrollDirection;
			if (scrollX < 0) scrollX = MAX_SCROLL; // 循环到255
			if (scrollX > MAX_SCROLL) scrollX = 0; // 循环到0
		}
		
		// 每帧都更新精灵的真实坐标（即使没有按键操作）
		// 这样可以确保精灵在滚动时保持正确的屏幕相对位置
		screen_to_real_coords(&playerSprite);
		
		// 总是需要重绘，因为子弹可能会移动
		// 即使need_redraw为0，也需要更新屏幕
		// 检测是否同时按下了多个方向键
		int multi_keys_pressed = 0;
		if (!(buttonState & KEY_LEFT) && !(buttonState & KEY_UP)) multi_keys_pressed = 1;
		if (!(buttonState & KEY_LEFT) && !(buttonState & KEY_DOWN)) multi_keys_pressed = 1;
		if (!(buttonState & KEY_RIGHT) && !(buttonState & KEY_UP)) multi_keys_pressed = 1;
		if (!(buttonState & KEY_RIGHT) && !(buttonState & KEY_DOWN)) multi_keys_pressed = 1;
		
		// 根据情况选择不同的绘制策略
		if (scrollDirection != 0 && multi_keys_pressed) {
			// 滚动并且按下2键：采用blit_test165.c方案，直接完全擦除，跳过复杂计算
			// 1. 先恢复背景，确保旧位置被正确清除，使用简单恢复方法
			restore_sprite_background(&prevPlayerSprite, &playerSprite, 1);
			
			// 2. 更新ShiftControl寄存器，实现硬件加速水平滚动
			// 参考h_scroll121.c，使用模运算实现循环滚动
			// 这里的(GRID_SIZE*1)是为了匹配扩展背景的宽度
			*ShiftControl = scrollX % (GRID_SIZE * 1);
			
			// 3. 然后绘制精灵到新位置
			draw_sprite(&playerSprite);
			
			// 4. 绘制所有子弹
			draw_bullets();
		} else {
			// 不滚动或滚动时单向运动：采用blit_test164.c方案，使用精细恢复
			// 1. 更新ShiftControl寄存器，实现硬件加速水平滚动
			// 参考h_scroll121.c，使用模运算实现循环滚动
			// 这里的(GRID_SIZE*1)是为了匹配扩展背景的宽度
			*ShiftControl = scrollX % (GRID_SIZE * 1);
			
			// 2. 先绘制精灵到新位置
			draw_sprite(&playerSprite);
			
			// 3. 然后进行恢复背景，使用精细恢复方法
			restore_sprite_background(&prevPlayerSprite, &playerSprite, 0);
			
			// 4. 绘制所有子弹
			draw_bullets();
		}
	}
	
	return 0;
}
