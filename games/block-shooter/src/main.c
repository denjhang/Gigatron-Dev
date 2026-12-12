#include <stdio.h>
#include <string.h>
#include <conio.h>
#include <gigatron/libc.h>
#include <gigatron/sys.h>
#include <gigatron/console.h>
#include <gigatron/kbget.h>

#define WIDTH 160
#define HEIGHT 120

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
    int x, y;       // 精灵的当前位置
    int w, h;       // 精灵的宽度和高度
    int color;      // 精灵的颜色
    int init_x, init_y; // 精灵的初始位置
    int width_units;  // 宽度单位数（1-4，每个单位6像素）
    int height_units; // 高度单位数（1-4，每个单位6像素）
} Sprite;

/* 精灵位置变量 */
static Sprite playerSprite;
static Sprite prevPlayerSprite;

static byte frame_counter = 0; // 添加帧计数器

void bg()
{
	int i;
	clrscr();
	SYS_Fill(makew(8,0), 0x10, makew(120,160));
	for (i=0; i!=120; i+=10)
		SYS_Fill(makew(8+i,0), 0x20, makew(1,160));
	for (i=0; i!=160; i+=10)
		SYS_Fill(makew(8,i), 0x30, makew(120,1));
}

/* 初始化精灵 */
static void init_sprite(Sprite *sprite, int x, int y, int w, int h, int color)
{
	sprite->x = x;
	sprite->y = y;
	sprite->init_x = x;
	sprite->init_y = y;
	sprite->w = w;
	sprite->h = h;
	sprite->color = color;
	sprite->width_units = 1;  // 默认宽度单位数为1
	sprite->height_units = 1; // 默认高度单位数为1
}

/* 恢复精灵位置的背景 - 使用blit恢复变化的区域，只恢复更改部分 */
static void restore_sprite_background(Sprite *prev, Sprite *current)
{
    // 如果精灵位置和尺寸都没有改变，则不需要恢复
    if (prev->x == current->x && prev->y == current->y &&
        prev->w == current->w && prev->h == current->h) {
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

/* 绘制精灵 - 使用精灵指令，支持多个精灵拼接 */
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
			// 计算每个精灵的位置
			unsigned int addr = makew(8+sprite->y + row*6, sprite->x + col*6);
			SYS_Sprite6(sprite_data, (void*)addr);
		}
	}
}

/* 执行按键动作 - 恢复大小调整功能 */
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
			if (sprite->x > 10) {
				sprite->x -= 1;
				need_redraw = 1;
			}
		}
		if(!(buttonState & KEY_RIGHT)) {
			if (sprite->x < 150 - sprite->w) {
				sprite->x += 1;
				need_redraw = 1;
			}
		}
		if(!(buttonState & KEY_UP)) {
			if (sprite->y > 10) {
				sprite->y -= 1;
				need_redraw = 1;
			}
		}
		if(!(buttonState & KEY_DOWN)) {
			if (sprite->y < 110 - sprite->h) {
				sprite->y += 1;
				need_redraw = 1;
			}
		}
	}
	
	// 切换精灵大小 - 使用KEY_A键，在1x1，2x2，4x4之间循环
	if(!(buttonState & KEY_A)) {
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
	
	// 添加重置精灵位置的功能 - 使用SELECT键
	if(!(buttonState & KEY_SELECT)) {
		// 重置到初始位置
		sprite->x = sprite->init_x;
		sprite->y = sprite->init_y;
		need_redraw = 1;
	}
	
	return need_redraw;
}


int main()
{
	init_sprite(&playerSprite, WIDTH / 2 - 3, HEIGHT / 2 - 3, 6, 6, 0x3F);
	
	SYS_SetMode(1);
	bg();
	// 初始绘制精灵 - 使用精灵指令
	draw_sprite(&playerSprite);
	prevPlayerSprite = playerSprite;

	while(1) {
		byte nextFrame = frameCount + 1;
		while (frameCount != nextFrame) /**/ ;
		
		prevPlayerSprite = playerSprite;
		// 处理按键
		int need_redraw = execute_key_action(&playerSprite);
		
		if (need_redraw) {
			// 1. 先绘制精灵到新位置
			draw_sprite(&playerSprite);
			
			// 2. 然后进行恢复背景
			restore_sprite_background(&prevPlayerSprite, &playerSprite);
		}
	}
	
	return 0;
}
