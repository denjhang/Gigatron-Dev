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
#define CORNER_SIZE 10 // 角落区域大小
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

#define MAX_BULLETS 4     // 最大子弹数量
static Bullet bullets[MAX_BULLETS];  // 子弹数组
static int active_bullet_count = 0; // 活跃子弹计数

/* 敌人结构体 */
typedef struct {
    Sprite sprite;          // 敌人精灵
    int world_x, world_y;  // 敌人在游戏世界中的绝对坐标
    int dx, dy;            // 敌人移动方向和速度
    int active;            // 敌人是否活跃
    int health;            // 敌人血量
    int move_type;         // 移动类型：0=直线，1=随机曲线，2=追击玩家, 3=慢速环绕
    int speed;             // 移动速度(1-3)
    int curve_counter;     // 用于随机曲线移动的计数器
    int distance_traveled;  // 敌人移动的距离
    int original_color;    // 敌人原始颜色
    int hit_color_index;   // 被击中后的颜色阶段索引
    int orbit_angle;       // 环绕运动的角度
    int orbit_radius;      // 环绕运动的半径
    int orbit_center_x;    // 环绕运动的中心X
    int orbit_center_y;    // 环绕运动的中心Y
} Enemy;

#define MAX_ENEMIES 7       // 最大敌人数量
static Enemy enemies[MAX_ENEMIES];  // 敌人数组
static int active_enemy_count = 0;   // 活跃敌人计数
static int enemy_spawn_timer = 0;    // 敌人生成计时器
static int enemy_hit_count = 0;      // 敌人成功袭击玩家的次数

// 新增全局变量
static int current_difficulty = 1;     // 当前难度指数，初始为1
static int enemies_killed_for_difficulty = 0; // 用于难度提升的击杀计数
static int max_active_enemies = 3;     // 当前允许的最大活动敌人数量，初始为3
static int player_total_kills = 0;     // 玩家总击杀数，用于奖励

// 敌人被击中后的颜色序列，从白色开始，然后逐渐变暗
static int enemy_hit_colors[] = {0x3F, 0x3E, 0x3C, 0x3A, 0x38, 0x36, 0x34, 0x32, 0x30}; // 白色，黄色，橙色，绿色，青色，蓝色，紫色，红色，黑色
#define MAX_ENEMY_HIT_COLORS (sizeof(enemy_hit_colors) / sizeof(enemy_hit_colors[0]))

/* 玩家生命值系统 */
static int player_lives = 3;         // 玩家生命值
static int player_colors[] = {0x3F, 0x0F, 0x03}; // 玩家颜色：白色、浅蓝、红色
static int current_player_color_index = 0;       // 当前玩家颜色索引

/* 精灵位置变量 */
static Sprite playerSprite;
static Sprite prevPlayerSprite;
static int player_speed = 3; // 主角移动速度，初始为3
static int player_kill_count = 0; // 玩家击杀敌人计数

static byte frame_counter = 0; // 添加帧计数器
static int scrollX = 0; // 水平滚动偏移量
static int scrollDirection = 0; // 滚动方向：-1向左，0不滚动，1向右
static byte *ShiftControl = (byte*)0x0101; // ShiftControl 寄存器地址

// 新增滚动相关变量
static int total_scrolled_distance = 0; // 总滚动距离
static int enemy_spawn_frequency_divisor = 1; // 敌人生成频率除数，初始为1
static int enemy_spawn_max_count_increase = 0; // 敌人生成最大数量增加值，初始为0

// 新增自动滚动相关变量
static int auto_scroll_active = 0; // 自动滚动是否激活
static int auto_scroll_target_distance = 0; // 自动滚动的目标距离
static int auto_scroll_current_distance = 0; // 当前自动滚动的距离
static int auto_scroll_direction = 0; // 自动滚动的方向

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
    active_bullet_count = 0; // 初始化活跃子弹计数
}

/* 初始化敌人系统 */
static void init_enemies()
{
    int i;
    for (i = 0; i < MAX_ENEMIES; i++) {
        enemies[i].active = 0;
        enemies[i].sprite.w = 6;  // 敌人大小与方块相同
        enemies[i].sprite.h = 6;
        enemies[i].sprite.width_units = 1;
        enemies[i].sprite.height_units = 1;
    }
    active_enemy_count = 0; // 初始化活跃敌人计数
    enemy_spawn_timer = 0;  // 初始化敌人生成计时器
}

/* 生成新敌人 */
static void spawn_enemy()
{
    int i;
    
    // 检查是否已达到最大敌人数量
    if (active_enemy_count >= max_active_enemies) {
        return;
    }
    
    // 找到一个未使用的敌人槽位
    for (i = 0; i < MAX_ENEMIES; i++) {
        if (!enemies[i].active) {
            // 定义所有可能的敌人颜色
            int available_colors[] = {0x3E, 0x3C, 0x3A, 0x38, 0x36}; // 黄色、橙色、绿色、青色、蓝色
            int color_count = sizeof(available_colors) / sizeof(available_colors[0]);
            int selected_color;
            
            // 随机选择一个颜色，确保不与主角颜色相同
            int valid_color_found = 0;
            int attempts = 0;
            int color_idx; // 将声明移到循环外部
            while (!valid_color_found && attempts < 100) { // 增加尝试次数以确保找到不同颜色
                selected_color = available_colors[SYS_Random() % color_count];
                if (selected_color != playerSprite.color) {
                    enemies[i].sprite.color = selected_color;
                    valid_color_found = 1;
                }
                attempts++;
            }
            // 如果100次尝试都失败，使用第一个不等于主角颜色的颜色
            if (!valid_color_found) {
                for (color_idx = 0; color_idx < color_count; color_idx++) {
                    if (available_colors[color_idx] != playerSprite.color) {
                        enemies[i].sprite.color = available_colors[color_idx];
                        break;
                    }
                }
            }
            
            // 根据颜色设置血量
            switch (enemies[i].sprite.color) {
                case 0x3E: // 黄色
                    enemies[i].health = 3;
                    break;
                case 0x3C: // 橙色
                    enemies[i].health = 2;
                    break;
                default: // 绿色、青色、蓝色
                    enemies[i].health = 1;
                    break;
            }
            
            // 保存原始颜色
            enemies[i].original_color = enemies[i].sprite.color;
            // 初始化被击中颜色阶段索引
            enemies[i].hit_color_index = 0;
            
            // 根据敌人成功袭击次数设置最低速度
            int min_speed = 1;
            if (enemy_hit_count >= 5) {
                min_speed = 3; // 被袭击5次后，最低速度为3
            } else if (enemy_hit_count >= 3) {
                min_speed = 2; // 被袭击3次后，最低速度为2
            }
            
            // 设置移动速度（min_speed到5）
            enemies[i].speed = (SYS_Random() % (6 - min_speed)) + min_speed;
            
            // 从屏幕边缘随机位置生成，避开四个角落的10x10区域
            int edge = SYS_Random() % 4; // 0=上，1=右，2=下，3=左
            int spawn_x, spawn_y;
            int border_margin = 10; // 屏幕边框10像素
            int initial_move_type = -1; // -1表示未确定，0表示强制直线向内，1表示随机选择

            switch (edge) {
                case 0: // 上边缘
                    do {
                        spawn_x = SYS_Random() % (WIDTH - enemies[i].sprite.w);
                        spawn_y = 1;
                    } while ((spawn_x < border_margin && spawn_y < border_margin) ||
                             (spawn_x + enemies[i].sprite.w > WIDTH - border_margin && spawn_y < border_margin));
                    break;
                case 1: // 右边缘
                    do {
                        spawn_x = WIDTH - enemies[i].sprite.w - 1;
                        spawn_y = SYS_Random() % (HEIGHT - enemies[i].sprite.h);
                    } while ((spawn_x + enemies[i].sprite.w > WIDTH - border_margin && spawn_y < border_margin) ||
                             (spawn_x + enemies[i].sprite.w > WIDTH - border_margin && spawn_y + enemies[i].sprite.h > HEIGHT - border_margin));
                    break;
                case 2: // 下边缘
                    do {
                        spawn_x = SYS_Random() % (WIDTH - enemies[i].sprite.w);
                        spawn_y = HEIGHT - enemies[i].sprite.h - 1;
                    } while ((spawn_x < border_margin && spawn_y + enemies[i].sprite.h > HEIGHT - border_margin) ||
                             (spawn_x + enemies[i].sprite.w > WIDTH - border_margin && spawn_y + enemies[i].sprite.h > HEIGHT - border_margin));
                    break;
                case 3: // 左边缘
                    do {
                        spawn_x = 1;
                        spawn_y = SYS_Random() % (HEIGHT - enemies[i].sprite.h);
                    } while ((spawn_x < border_margin && spawn_y < border_margin) ||
                             (spawn_x < border_margin && spawn_y + enemies[i].sprite.h > HEIGHT - border_margin));
                    break;
            }
            
            enemies[i].world_x = spawn_x;
            enemies[i].world_y = spawn_y;
            
            // 根据滚动偏移量计算屏幕坐标
            enemies[i].sprite.screen_x = enemies[i].world_x - (scrollX % GRID_SIZE);
            enemies[i].sprite.screen_y = enemies[i].world_y;
 
            // 检查敌人是否在屏幕边框10像素内
            int is_near_border = 0;
            if (enemies[i].world_x < border_margin || enemies[i].world_x + enemies[i].sprite.w > WIDTH - border_margin ||
                enemies[i].world_y < border_margin || enemies[i].world_y + enemies[i].sprite.h > HEIGHT - border_margin) {
                is_near_border = 1;
            }

            if (is_near_border) {
                // 如果在边框附近，强制直线向内移动
                enemies[i].move_type = 0; // 直线移动
                int center_x = WIDTH / 2;
                int center_y = HEIGHT / 2;
                int dx = center_x - enemies[i].world_x;
                int dy = center_y - enemies[i].world_y;
                
                int length = abs(dx) + abs(dy);
                if (length > 0) {
                    enemies[i].dx = (dx * enemies[i].speed) / length;
                    enemies[i].dy = (dy * enemies[i].speed) / length;
                } else {
                    enemies[i].dx = (SYS_Random() % 3 - 1) * enemies[i].speed;
                    enemies[i].dy = (SYS_Random() % 3 - 1) * enemies[i].speed;
                }
                
                // 确保至少向内移动1像素
                if (enemies[i].world_x < border_margin && enemies[i].dx <= 0) enemies[i].dx = 1;
                if (enemies[i].world_x + enemies[i].sprite.w > WIDTH - border_margin && enemies[i].dx >= 0) enemies[i].dx = -1;
                if (enemies[i].world_y < border_margin && enemies[i].dy <= 0) enemies[i].dy = 1;
                if (enemies[i].world_y + enemies[i].sprite.h > HEIGHT - border_margin && enemies[i].dy >= 0) enemies[i].dy = -1;

            } else {
                // 否则，随机选择移动类型（0=直线，1=随机曲线，2=追击玩家，3=慢速环绕）
                enemies[i].move_type = SYS_Random() % 4; // 增加一种移动类型
                
                if (enemies[i].move_type == 3) { // 慢速环绕
                    enemies[i].orbit_center_x = enemies[i].world_x;
                    enemies[i].orbit_center_y = enemies[i].world_y;
                    enemies[i].orbit_radius = (SYS_Random() % 20) + 10; // 10-30像素半径
                    enemies[i].orbit_angle = SYS_Random() % 360; // 随机初始角度
                    enemies[i].dx = 0; // 环绕运动不直接使用dx, dy
                    enemies[i].dy = 0;
                } else { // 直线、随机曲线、追击玩家
                    int center_x = WIDTH / 2;
                    int center_y = HEIGHT / 2;
                    int dx = center_x - enemies[i].world_x;
                    int dy = center_y - enemies[i].world_y;
                    
                    int length = abs(dx) + abs(dy);
                    if (length > 0) {
                        enemies[i].dx = (dx * enemies[i].speed) / length;
                        enemies[i].dy = (dy * enemies[i].speed) / length;
                    } else {
                        enemies[i].dx = (SYS_Random() % 3 - 1) * enemies[i].speed;
                        enemies[i].dy = (SYS_Random() % 3 - 1) * enemies[i].speed;
                    }
                }
            }
            
            // 初始化曲线移动计数器
            enemies[i].curve_counter = 0;
            
            // 初始化移动距离
            enemies[i].distance_traveled = 0;
            
            // 转换为真实坐标
            screen_to_real_coords(&enemies[i].sprite);
            
            // 激活敌人
            enemies[i].active = 1;
            active_enemy_count++;
            
            break;
        }
    }
}

/* 发射子弹 */
static void shoot_bullets(int direction)
{
    int i;
    
    // 检查活跃子弹数量是否已达到上限
    if (active_bullet_count >= 4) {
        return;
    }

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
                active_bullet_count++; // 增加活跃子弹计数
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
                active_bullet_count++; // 增加活跃子弹计数
                break;
            }
        }
    } else if (direction == 1) {  // B键：上下发射
  sound_set_timer(1);
  sound_on(1, 1900, 63, 3);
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
                active_bullet_count++; // 增加活跃子弹计数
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
                active_bullet_count++; // 增加活跃子弹计数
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
                active_bullet_count--; // 减少活跃子弹计数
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

/* 更新敌人位置 */
static void update_enemies()
{
    int i;
    for (i = 0; i < MAX_ENEMIES; i++) {
        if (enemies[i].active) {
            // 保存旧位置
            Sprite prev_enemy = enemies[i].sprite;
            
            // 根据移动类型更新世界坐标
            switch (enemies[i].move_type) {
                case 0: // 直线移动
                    enemies[i].world_x += enemies[i].dx;
                    enemies[i].world_y += enemies[i].dy;
                    break;
                    
                case 1: // 随机曲线移动
                    enemies[i].curve_counter++;
                    // 每隔一段时间改变方向
                    if (enemies[i].curve_counter % 20 == 0) {
                        enemies[i].dx = (SYS_Random() % 3 - 1) * enemies[i].speed;
                        enemies[i].dy = (SYS_Random() % 3 - 1) * enemies[i].speed;
                    }
                    enemies[i].world_x += enemies[i].dx;
                    enemies[i].world_y += enemies[i].dy;
                    break;
                    
                case 2: // 追击玩家
                    {
                        // 计算朝向玩家的方向 (基于玩家的屏幕坐标，因为玩家是相对屏幕静止的)
                        int dx = playerSprite.screen_x - enemies[i].sprite.screen_x;
                        int dy = playerSprite.screen_y - enemies[i].sprite.screen_y;
                        
                        // 归一化方向向量并应用速度
                        int length = abs(dx) + abs(dy); // 简化的距离计算
                        if (length > 0) {
                            enemies[i].dx = (dx * enemies[i].speed) / length;
                            enemies[i].dy = (dy * enemies[i].speed) / length;
                        }
                        
                        enemies[i].world_x += enemies[i].dx;
                        enemies[i].world_y += enemies[i].dy;
                    }
                    break;
                case 3: // 慢速环绕运动
                    {
                        // 每隔几帧更新一次角度，实现慢速环绕
                        if (frame_counter % 2 == 0) { // 每2帧更新一次
                            enemies[i].orbit_angle = (enemies[i].orbit_angle + enemies[i].speed) % 360;
                        }
                        
                        // 计算新的世界坐标
                        // 简化三角函数，使用近似值或查表法
                        // 这里为了简化，直接使用cos和sin的整数近似值
                        // 实际Gigatron上需要实现或使用库函数
                        // 模拟慢速环绕运动：在小范围内随机改变方向
                        if (frame_counter % 5 == 0) { // 每5帧改变一次方向，模拟慢速
                            enemies[i].dx = (SYS_Random() % 3 - 1); // -1, 0, 1
                            enemies[i].dy = (SYS_Random() % 3 - 1); // -1, 0, 1
                        }
                        enemies[i].world_x += enemies[i].dx;
                        enemies[i].world_y += enemies[i].dy;
                        
                        // 确保敌人不会离开屏幕
                        if (enemies[i].world_x < 0) enemies[i].world_x = 0;
                        if (enemies[i].world_x + enemies[i].sprite.w > WIDTH) enemies[i].world_x = WIDTH - enemies[i].sprite.w;
                        if (enemies[i].world_y < 0) enemies[i].world_y = 0;
                        if (enemies[i].world_y + enemies[i].sprite.h > HEIGHT) enemies[i].world_y = HEIGHT - enemies[i].sprite.h;
                    }
                    break;
            }
            
            // 更新移动距离
            enemies[i].distance_traveled += abs(enemies[i].dx) + abs(enemies[i].dy);

            // 如果屏幕正在滚动，调整敌人的世界坐标以抵消滚动，使其在屏幕上的相对位置保持不变
            if (scrollDirection != 0) {
                enemies[i].world_x -= scrollDirection; // 与scrollDirection方向相反
            }
            
            // 敌人的屏幕相对坐标直接等于其世界坐标
            enemies[i].sprite.screen_x = enemies[i].world_x;
            enemies[i].sprite.screen_y = enemies[i].world_y;
            
            // 转换为真实坐标
            screen_to_real_coords(&enemies[i].sprite);
            
            // 检查边界：敌人必须在屏幕内移动至少20像素才会离开屏幕
            int enemy_left = enemies[i].world_x;
            int enemy_right = enemies[i].world_x + enemies[i].sprite.w;
            int enemy_top = enemies[i].world_y;
            int enemy_bottom = enemies[i].world_y + enemies[i].sprite.h;

            int is_in_top_left_corner_area = (enemy_left < CORNER_SIZE && enemy_top < CORNER_SIZE);
            int is_in_top_right_corner_area = (enemy_right > WIDTH - CORNER_SIZE && enemy_top < CORNER_SIZE);
            int is_in_bottom_left_corner_area = (enemy_left < CORNER_SIZE && enemy_bottom > HEIGHT - CORNER_SIZE);
            int is_in_bottom_right_corner_area = (enemy_right > WIDTH - CORNER_SIZE && enemy_bottom > HEIGHT - CORNER_SIZE);

            // 检查敌人是否试图离开屏幕
            if (enemy_left < 0 || enemy_right > WIDTH || enemy_top < 0 || enemy_bottom > HEIGHT) {
                // 如果在角落区域，则强制反弹
                if (is_in_top_left_corner_area || is_in_top_right_corner_area || is_in_bottom_left_corner_area || is_in_bottom_right_corner_area) {
                    // 钳制位置以保持在屏幕内
                    if (enemy_left < 0) enemies[i].world_x = 0;
                    if (enemy_right > WIDTH) enemies[i].world_x = WIDTH - enemies[i].sprite.w;
                    if (enemy_top < 0) enemies[i].world_y = 0;
                    if (enemy_bottom > HEIGHT) enemies[i].world_y = HEIGHT - enemies[i].sprite.h;
                    // 反转方向
                    enemies[i].dx = -enemies[i].dx;
                    enemies[i].dy = -enemies[i].dy;
                } else {
                    // 如果不在角落区域，并且已经移动了足够距离，则销毁敌人
                    // 环绕运动的敌人不应该被销毁，除非它被击中
                    if (enemies[i].move_type != 3 && enemies[i].distance_traveled >= 20) {
                        enemies[i].active = 0;
                        active_enemy_count--;
                        restore_sprite_background(&prev_enemy, &enemies[i].sprite, 1);
                    } else if (enemies[i].move_type != 3) { // 非环绕运动的敌人，未移动足够距离
                        // 钳制到屏幕边缘并反转方向
                        if (enemy_left < 0) enemies[i].world_x = 0;
                        if (enemy_right > WIDTH) enemies[i].world_x = WIDTH - enemies[i].sprite.w;
                        if (enemy_top < 0) enemies[i].world_y = 0;
                        if (enemy_bottom > HEIGHT) enemies[i].world_y = HEIGHT - enemies[i].sprite.h;
                        enemies[i].dx = -enemies[i].dx;
                        enemies[i].dy = -enemies[i].dy;
                    }
                }
            } else {
                // 如果没有离开屏幕，则恢复背景
                restore_sprite_background(&prev_enemy, &enemies[i].sprite, 0);
            }
        }
    }
}

/* 绘制所有活跃的敌人 */
static void draw_enemies()
{
    int i;
    for (i = 0; i < MAX_ENEMIES; i++) {
        if (enemies[i].active) {
            // 检查敌人是否在可见屏幕范围内
            if (enemies[i].sprite.screen_x >= 0 &&
                enemies[i].sprite.screen_x <= WIDTH - enemies[i].sprite.w &&
                enemies[i].sprite.screen_y >= 0 &&
                enemies[i].sprite.screen_y <= HEIGHT - enemies[i].sprite.h) {
                draw_sprite(&enemies[i].sprite);
            }
        }
    }
}

/* 检查子弹和敌人的碰撞 */
static void check_bullet_enemy_collisions()
{
    int i, j;
    
    for (i = 0; i < MAX_BULLETS; i++) {
        if (bullets[i].active) {
            for (j = 0; j < MAX_ENEMIES; j++) {
                if (enemies[j].active) {
                    // 简单的矩形碰撞检测
                    if (bullets[i].sprite.screen_x < enemies[j].sprite.screen_x + enemies[j].sprite.w &&
                        bullets[i].sprite.screen_x + bullets[i].sprite.w > enemies[j].sprite.screen_x &&
                        bullets[i].sprite.screen_y < enemies[j].sprite.screen_y + enemies[j].sprite.h &&
                        bullets[i].sprite.screen_y + bullets[i].sprite.h > enemies[j].sprite.screen_y) {
                        
                        // 碰撞发生，减少敌人血量
                        enemies[j].health--;
                        
                        // 销毁子弹
                        bullets[i].active = 0;
                        active_bullet_count--;
                        
                        // 敌人被击中后颜色阶段性变化
                        enemies[j].hit_color_index++;
                        if (enemies[j].hit_color_index >= MAX_ENEMY_HIT_COLORS) {
                            enemies[j].hit_color_index = MAX_ENEMY_HIT_COLORS - 1; // 达到最大阶段后保持最后一个颜色
                        }
                        
                        // 设置敌人颜色，确保不与玩家颜色相同
                        int new_color = enemy_hit_colors[enemies[j].hit_color_index];
                        if (new_color == playerSprite.color) {
                            // 如果新颜色与玩家颜色相同，尝试下一个颜色
                            enemies[j].hit_color_index++;
                            if (enemies[j].hit_color_index >= MAX_ENEMY_HIT_COLORS) {
                                enemies[j].hit_color_index = 0; // 循环到第一个颜色
                            }
                            new_color = enemy_hit_colors[enemies[j].hit_color_index];
                        }
                        enemies[j].sprite.color = new_color;
                        
                        // 如果敌人血量为0，销毁敌人并擦除
                        if (enemies[j].health <= 0) {
                            // 擦除敌人
                            restore_sprite_background(&enemies[j].sprite, &enemies[j].sprite, 1);
                            enemies[j].active = 0;
                            active_enemy_count--;
                            
                            // 增加玩家击杀计数
                            player_kill_count++;
                            player_total_kills++; // 新增：更新总击杀数

                            // 难度提升：每击杀5个敌人增加难度1，活动敌人数量加1，最多5
                            enemies_killed_for_difficulty++;
                            if (enemies_killed_for_difficulty >= 5) {
                                enemies_killed_for_difficulty = 0; // 重置计数
                                if (current_difficulty < 5) { // 难度最多为5
                                    current_difficulty++;
                                    if (max_active_enemies < 7) { // 活动敌人数量最多为7
                                        max_active_enemies++;
                                    }
                                }
                            }

                            // 奖励：每击杀5个敌人增加生命1并且恢复颜色
                            if (player_total_kills % 5 == 0) {
                                player_lives++; // 增加生命
                                // 恢复颜色到初始状态
                                current_player_color_index = 0;
                                playerSprite.color = player_colors[current_player_color_index];
                            }
                            
                            // 每击杀2个敌人，速度增加1，但不大于7
                            if (player_kill_count % 2 == 0) {
                                player_speed++;
                                if (player_speed > 7) {
                                    player_speed = 7;
                                }
                            }
                        } else {
                            // 即使敌人没有死亡，也要擦除当前位置
                            restore_sprite_background(&enemies[j].sprite, &enemies[j].sprite, 1);
                        }
                        
                        // 播放击中音效
                        sound_set_timer(1);
                        sound_on(1, 1500, 63, 0);
                        
                        break; // 一个子弹只能击中一个敌人
                    }
                }
            }
        }
    }
}

/* 检查玩家和敌人的碰撞 */
static int check_player_enemy_collision()
{
    int i;
    
    for (i = 0; i < MAX_ENEMIES; i++) {
        if (enemies[i].active) {
            // 简单的矩形碰撞检测
            if (playerSprite.screen_x < enemies[i].sprite.screen_x + enemies[i].sprite.w &&
                playerSprite.screen_x + playerSprite.w > enemies[i].sprite.screen_x &&
                playerSprite.screen_y < enemies[i].sprite.screen_y + enemies[i].sprite.h &&
                playerSprite.screen_y + playerSprite.h > enemies[i].sprite.screen_y) {
                
                // 碰撞发生，玩家失去一条生命
                player_lives--;
                
                // 增加敌人成功袭击次数
                enemy_hit_count++;
                
                // 主角速度减小1，但不小于1
                player_speed--;
                if (player_speed < 1) {
                    player_speed = 1;
                }
                
                // 切换玩家颜色
                current_player_color_index++;
                if (current_player_color_index >= 3) {
                    current_player_color_index = 0;
                }
                playerSprite.color = player_colors[current_player_color_index];
                
                // 播放受伤音效
                sound_set_timer(1);
                sound_on(1, 800, 63, 0);
                
                // 擦除并销毁碰撞的敌人
                restore_sprite_background(&enemies[i].sprite, &enemies[i].sprite, 1);
                enemies[i].active = 0;
                active_enemy_count--;
                
                return 1; // 返回碰撞发生
            }
        }
    }
    
    return 0; // 没有碰撞
}

/* 重置游戏 */
static void reset_game()
{
    // 重置玩家位置和生命值
    init_sprite(&playerSprite, WIDTH / 2 - 3, HEIGHT / 2 - 3, 6, 6, 0x3F);
    player_lives = 3;
    current_player_color_index = 0;
    playerSprite.color = player_colors[current_player_color_index];
    
    // 重置玩家速度和击杀计数
    player_speed = 3;
    player_kill_count = 0;
    
    // 重置子弹系统
    init_bullets();
    
    // 重置敌人系统
    init_enemies();
    
    // 重置敌人成功袭击次数
    enemy_hit_count = 0;
    
    // 新增：重置难度和击杀相关变量
    current_difficulty = 1;
    enemies_killed_for_difficulty = 0;
    max_active_enemies = 1;
    player_total_kills = 0;
    
    // 重置滚动相关变量
    scrollX = 0;
    scrollDirection = 0;
    *ShiftControl = 0;
    total_scrolled_distance = 0;
    enemy_spawn_frequency_divisor = 1;
    enemy_spawn_max_count_increase = 0;
    auto_scroll_active = 0;
    auto_scroll_target_distance = 0;
    auto_scroll_current_distance = 0;
    auto_scroll_direction = 0;
    
    // 重绘背景
    bg();
    
    // 播放重置音效
    sound_set_timer(1);
    sound_on(1, 1000, 63, 10);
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
		// A键发射左右子弹
		if(!(buttonState & KEY_A)) {
			shoot_bullets(0);  // 0表示左右发射
		}
		
		// B键发射上下子弹 - 在滚动时禁止发射纵向子弹
		if(!(buttonState & KEY_B) && scrollDirection == 0) {
			shoot_bullets(1);  // 1表示上下发射
		}

		// 检查每个按键是否被按下
		if(!(buttonState & KEY_LEFT)) {
			if (sprite->screen_x > 10) {
				sprite->screen_x -= player_speed;  // 更新屏幕相对位置，使用player_speed
				need_redraw = 1;
			} else {
				// 玩家不再控制滚动
			}
		}
		if(!(buttonState & KEY_RIGHT)) {
			if (sprite->screen_x < 150 - sprite->w) {
				sprite->screen_x += player_speed;  // 更新屏幕相对位置，使用player_speed
				need_redraw = 1;
			} else {
				// 玩家不再控制滚动
			}
		}
		if(!(buttonState & KEY_UP)) {
			if (sprite->screen_y > 10) {
				sprite->screen_y -= player_speed;  // 更新屏幕相对位置，使用player_speed
				need_redraw = 1;
			}
		}
		if(!(buttonState & KEY_DOWN)) {
			if (sprite->screen_y < 110 - sprite->h) {
				sprite->screen_y += player_speed;  // 更新屏幕相对位置，使用player_speed
				need_redraw = 1;
			}
		}
	}

	// 玩家不再控制滚动，所以这里不需要停止滚动
	// if ((buttonState & KEY_LEFT) && (buttonState & KEY_RIGHT)) {
	// 	scrollDirection = 0;
	// 	need_redraw = 1;
	// }

	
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
	
	// 初始化敌人系统
	init_enemies();
	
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
		
		// 更新敌人位置
		update_enemies();
		
		// 检查子弹和敌人的碰撞
		check_bullet_enemy_collisions();
		
		// 检查玩家和敌人的碰撞
		int collision = check_player_enemy_collision();
		
		// 如果玩家失去所有生命，重置游戏
		if (player_lives <= 0) {
			reset_game();
			continue; // 跳过本帧的其余部分
		}
		
		// 生成新敌人
		enemy_spawn_timer++;
		if (!auto_scroll_active && enemy_spawn_timer >= (30 / enemy_spawn_frequency_divisor)) { // 根据频率除数调整生成频率，自动滚动时禁止生成敌人
			enemy_spawn_timer = 0;
			// 确保屏幕上至少有1个活动敌人，并根据难度指数和滚动增加活动敌人数量
			if (active_enemy_count < (max_active_enemies + enemy_spawn_max_count_increase) || active_enemy_count < 1) {
				spawn_enemy();
			}
		}
		
		// 自动滚动逻辑
		if (active_enemy_count == 0 && !auto_scroll_active) {
			// 所有敌人被击杀，启动自动滚动
			auto_scroll_active = 1;
			auto_scroll_target_distance = 10; // 滚动10像素
			auto_scroll_current_distance = 0;
			auto_scroll_direction = 1; // 默认向右滚动
			scrollDirection = auto_scroll_direction; // 设置主滚动方向
		}

		if (auto_scroll_active) {
			int prev_scrollX = scrollX;
			scrollX += auto_scroll_direction; // 自动滚动速度为1像素/帧
			auto_scroll_current_distance++;

			if (scrollX < 0) scrollX = MAX_SCROLL; // 循环到MAX_SCROLL
			if (scrollX > MAX_SCROLL) scrollX = 0; // 循环到0

			// 更新总滚动距离
			total_scrolled_distance += abs(scrollX - prev_scrollX);
			
			// 每滚动20像素，敌人生成频率减半
			if (total_scrolled_distance >= 20 * enemy_spawn_frequency_divisor) {
				enemy_spawn_frequency_divisor *= 2;
			}
			
			// 每滚动40像素，敌人生成最大数量加1
			if (total_scrolled_distance >= 40 * (enemy_spawn_max_count_increase + 1)) {
				enemy_spawn_max_count_increase++;
			}

			if (auto_scroll_current_distance >= auto_scroll_target_distance) {
				// 达到目标距离，停止自动滚动
				auto_scroll_active = 0;
				auto_scroll_current_distance = 0;
				scrollDirection = 0; // 停止主滚动方向
			}
		} else {
			// 如果没有自动滚动，确保scrollDirection为0
			scrollDirection = 0;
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
			
			// 5. 绘制所有敌人
			draw_enemies();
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
			
			// 5. 绘制所有敌人
			draw_enemies();
		}
	}
	
	return 0;
}
