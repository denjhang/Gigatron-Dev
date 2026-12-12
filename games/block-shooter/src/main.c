#include <stdio.h>
#include <string.h>
#include <conio.h>
#include <gigatron/libc.h>
#include <gigatron/sys.h>
#include <gigatron/console.h>
#include <gigatron/kbget.h>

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
    int screen_x, screen_y; // 子弹在屏幕上的相对位置
    int x, y;       // 子弹在显存中的真实位置
    int w, h;       // 子弹的宽度和高度
    int color;      // 子弹的颜色
    int active;     // 子弹是否活跃
    int direction;  // 子弹方向：0=横向，1=纵向
    int speed;      // 子弹移动速度
} Bullet;

/* 精灵位置变量 */
static Sprite playerSprite;
static Sprite prevPlayerSprite;

/* 子弹相关变量 */
#define MAX_BULLETS 20  // 最大子弹数量
static Bullet bullets[MAX_BULLETS];  // 子弹数组
static int bullet_direction = 0;  // 子弹发射方向：0=横向，1=纵向
static byte last_shot_time = 0;  // 上次发射时间
static byte frame_counter = 0; // 添加帧计数器

/* 子弹精灵数据 - 横向子弹（长2宽1） */
static char horizontal_bullet_data[37] = {
    0, 0, 0, 0, 0, 0,  // 第一行：前2个像素为白色
    0, 0, 0, 0, 0, 0,        // 第二行
    0x3F, 0x3F, 0, 0, 0, 0,       // 第三行
    0x3F, 0x3F, 0, 0, 0, 0,        // 第四行
    0, 0, 0, 0, 0, 0,        // 第五行
    0, 0, 0, 0, 0, 0,        // 第六行
    250                       // 结束标记
};

/* 子弹精灵数据 - 纵向子弹（宽2长1） */
static char vertical_bullet_data[37] = {
    0, 0, 0x3F, 0x3F, 0, 0,     // 第一行：第一个像素为白色
    0, 0, 0x3F, 0x3F, 0, 0,     // 第二行：第一个像素为白色
    0, 0, 0, 0, 0, 0,        // 第三行
    0, 0, 0, 0, 0, 0,        // 第四行
    0, 0, 0, 0, 0, 0,        // 第五行
    0, 0, 0, 0, 0, 0,        // 第六行
    250                       // 结束标记
};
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

/* 初始化子弹系统 */
static void init_bullets()
{
    int i;
    for (i = 0; i < MAX_BULLETS; i++) {
        bullets[i].active = 0;
        bullets[i].direction = bullet_direction;
        bullets[i].speed = 30;  // 每帧30像素
    }
}

/* 发射子弹 */
static void shoot_bullet(Sprite *player)
{
    int i;
    byte current_time = frame_counter;
    
    // 检查发射间隔（半秒，假设60fps，半秒就是30帧）
    if (current_time - last_shot_time < 30) {
        return;
    }
    
    // 寻找未使用的子弹
    for (i = 0; i < MAX_BULLETS; i++) {
        if (!bullets[i].active) {
            // 初始化子弹
            bullets[i].active = 1;
            bullets[i].direction = bullet_direction;
            bullets[i].color = 0x3F;  // 固定为白色子弹
            
            // 从玩家中心点发射
            bullets[i].screen_x = player->screen_x + player->w / 2;
            bullets[i].screen_y = player->screen_y + player->h / 2;
            
            // 根据方向设置子弹尺寸
            if (bullet_direction == 0) {
                // 横向子弹：长2宽1
                bullets[i].w = 2;
                bullets[i].h = 1;
            } else {
                // 纵向子弹：宽2长1
                bullets[i].w = 1;
                bullets[i].h = 2;
            }
            
            // 转换为真实坐标
            bullets[i].x = bullets[i].screen_x + (scrollX % GRID_SIZE);
            if (bullets[i].x < 0) bullets[i].x += MAX_SCROLL + 1;
            if (bullets[i].x > MAX_SCROLL) bullets[i].x -= MAX_SCROLL + 1;
            bullets[i].y = bullets[i].screen_y;
            
            last_shot_time = current_time;
            break;
        }
    }
}

/* 更新子弹位置 */
static void update_bullets()
{
    int i;
    
    for (i = 0; i < MAX_BULLETS; i++) {
        if (bullets[i].active) {
            // 根据方向移动子弹
            if (bullets[i].direction == 0) {
                // 横向移动：左右两侧发射
                if (i % 2 == 0) {
                    // 向左移动
                    bullets[i].screen_x -= bullets[i].speed;
                } else {
                    // 向右移动
                    bullets[i].screen_x += bullets[i].speed;
                }
            } else {
                // 纵向移动：上下两侧发射
                if (i % 2 == 0) {
                    // 向上移动
                    bullets[i].screen_y -= bullets[i].speed;
                } else {
                    // 向下移动
                    bullets[i].screen_y += bullets[i].speed;
                }
            }
            
            // 转换为真实坐标
            bullets[i].x = bullets[i].screen_x + (scrollX % GRID_SIZE);
            if (bullets[i].x < 0) bullets[i].x += MAX_SCROLL + 1;
            if (bullets[i].x > MAX_SCROLL) bullets[i].x -= MAX_SCROLL + 1;
            bullets[i].y = bullets[i].screen_y;
            
            // 检查边界：允许飞出屏幕10像素，但接触边缘时消失
            if (bullets[i].screen_x < -10 || bullets[i].screen_x > WIDTH + 10 ||
                bullets[i].screen_y < -10 || bullets[i].screen_y > HEIGHT + 10) {
                bullets[i].active = 0;
            }
        }
    }
}

/* 绘制子弹 */
static void draw_bullets()
{
    int i;
    
    for (i = 0; i < MAX_BULLETS; i++) {
        if (bullets[i].active) {
            // 根据子弹方向选择预定义的精灵数据
            char *bullet_data;
            if (bullets[i].direction == 0) {
                // 横向子弹
                bullet_data = horizontal_bullet_data;
            } else {
                // 纵向子弹
                bullet_data = vertical_bullet_data;
            }
            
            // 绘制子弹精灵
            unsigned int addr = makew(8+bullets[i].y, bullets[i].x);
            SYS_Sprite6(bullet_data, (void*)addr);
        }
    }
}

/* 恢复子弹背景 */
static void restore_bullet_background()
{
    int i;
    
    for (i = 0; i < MAX_BULLETS; i++) {
        if (bullets[i].active) {
            // 恢复子弹位置的背景
            SYS_Blit(makew(8+bullets[i].y, bullets[i].x), makew(8+(bullets[i].y%10), bullets[i].x%10), makew(bullets[i].h, bullets[i].w));
        }
    }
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
	
	// 发射子弹 - 使用KEY_A键
	if(!(buttonState & KEY_A)) {
		shoot_bullet(sprite);
	}
	
	// 切换子弹方向 - 使用KEY_B键
	if(!(buttonState & KEY_B)) {
		bullet_direction = 1 - bullet_direction;  // 在0和1之间切换
	}
	
	// 切换精灵大小 - 使用KEY_SELECT键，在1x1，2x2，4x4之间循环
	if(!(buttonState & KEY_SELECT)) {
		// 根据当前大小切换到下一个大小
		if (sprite->width_units == 1 && sprite->height_units == 1) {
			// 从1x1切换到2x2
			sprite->width_units = 2;
			sprite->height_units = 2;
		} else if (sprite->width_units == 2 && sprite->height_units == 2) {
			// 从2x2切换到4x4
			sprite->width_units = 4;
			sprite->height_units = 4;
		} else {
			// 从4x4切换回1x1
			sprite->width_units = 1;
			sprite->height_units = 1;
		}
		
		// 更新实际的宽度和高度
		sprite->w = sprite->width_units * 6;
		sprite->h = sprite->height_units * 6;
		need_redraw = 1;
	}
	
	// 颜色调整 - 使用KEY_START键
	if(!(buttonState & KEY_START)) {
		// 改变颜色
		sprite->color = (sprite->color + 1) & 0x3F;
		need_redraw = 1;
	}
	
	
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
	
	SYS_SetMode(1);
	bg();
	// 初始绘制精灵 - 使用精灵指令
	draw_sprite(&playerSprite);
	prevPlayerSprite = playerSprite;
	videoTop_v5 = HEIGHT;  // Safe no-op on ROMs without videoTop
	videoTop_v5 = 0;  // 显示全部

	while(1) {
		byte nextFrame = frameCount + 1;
		while (frameCount != nextFrame) /**/ ;
		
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
		
		if (need_redraw) {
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
				
				// 2. 恢复子弹背景
				restore_bullet_background();
				
				// 3. 更新ShiftControl寄存器，实现硬件加速水平滚动
				// 参考h_scroll121.c，使用模运算实现循环滚动
				// 这里的(GRID_SIZE*1)是为了匹配扩展背景的宽度
				*ShiftControl = scrollX % (GRID_SIZE * 1);
				
				// 4. 然后绘制精灵到新位置
				draw_sprite(&playerSprite);
				
				// 5. 绘制子弹
				draw_bullets();
			} else {
				// 不滚动或滚动时单向运动：采用blit_test164.c方案，使用精细恢复
				// 1. 更新ShiftControl寄存器，实现硬件加速水平滚动
				// 参考h_scroll121.c，使用模运算实现循环滚动
				// 这里的(GRID_SIZE*1)是为了匹配扩展背景的宽度
				*ShiftControl = scrollX % (GRID_SIZE * 1);
				
				// 2. 先绘制精灵到新位置
				draw_sprite(&playerSprite);
				
				// 3. 绘制子弹
				draw_bullets();
				
				// 4. 然后进行恢复背景，使用精细恢复方法
				restore_sprite_background(&prevPlayerSprite, &playerSprite, 0);
			}
		}
	}
	
	return 0;
}
