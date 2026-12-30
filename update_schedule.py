from asyncore import write
from operator import is_
import re
BASE_FILE_PATH = './34team156_228998u_a_gmo.lsdl'
WRITE_FILE_PATH = './34team162_schedule.lsdl'

base_file = open(BASE_FILE_PATH, 'r')
write_file = open(WRITE_FILE_PATH, 'w')

write_file.truncate(0)

day_offset = 8


games_to_insert = [
    {"day": 1, "home": 1, "away": 34},
    {"day": 2, "home": 1, "away": 34},
    {"day": 3, "home": 1, "away": 34},
    {"day": 5, "home": 18, "away": 1},
    {"day": 6, "home": 18, "away": 1},
    {"day": 7, "home": 18, "away": 1},
    {"day": 2, "home": 2, "away": 33},
    {"day": 3, "home": 2, "away": 33},
    {"day": 4, "home": 2, "away": 33},
    {"day": 5, "home": 19, "away": 2},
    {"day": 6, "home": 19, "away": 2},
    {"day": 7, "home": 19, "away": 2},
    {"day": 1, "home": 3, "away": 32},
    {"day": 2, "home": 3, "away": 32},
    {"day": 3, "home": 3, "away": 32},
    {"day": 5, "home": 20, "away": 3},
    {"day": 6, "home": 20, "away": 3},
    {"day": 7, "home": 20, "away": 3},
    {"day": 2, "home": 4, "away": 31},
    {"day": 3, "home": 4, "away": 31},
    {"day": 4, "home": 4, "away": 31},
    {"day": 5, "home": 21, "away": 4},
    {"day": 6, "home": 21, "away": 4},
    {"day": 7, "home": 21, "away": 4},
    {"day": 1, "home": 5, "away": 30},
    {"day": 2, "home": 5, "away": 30},
    {"day": 3, "home": 5, "away": 30},
    {"day": 5, "home": 22, "away": 5},
    {"day": 6, "home": 22, "away": 5},
    {"day": 7, "home": 22, "away": 5},
    {"day": 2, "home": 6, "away": 29},
    {"day": 3, "home": 6, "away": 29},
    {"day": 4, "home": 6, "away": 29},
    {"day": 5, "home": 23, "away": 6},
    {"day": 6, "home": 23, "away": 6},
    {"day": 7, "home": 23, "away": 6},
    {"day": 1, "home": 7, "away": 28},
    {"day": 2, "home": 7, "away": 28},
    {"day": 3, "home": 7, "away": 28},
    {"day": 5, "home": 24, "away": 7},
    {"day": 6, "home": 24, "away": 7},
    {"day": 7, "home": 24, "away": 7},
    {"day": 2, "home": 8, "away": 27},
    {"day": 3, "home": 8, "away": 27},
    {"day": 4, "home": 8, "away": 27},
    {"day": 5, "home": 25, "away": 8},
    {"day": 6, "home": 25, "away": 8},
    {"day": 7, "home": 25, "away": 8},
    {"day": 1, "home": 9, "away": 25},
    {"day": 2, "home": 9, "away": 25},
    {"day": 3, "home": 9, "away": 25},
    {"day": 5, "home": 26, "away": 9},
    {"day": 6, "home": 26, "away": 9},
    {"day": 7, "home": 26, "away": 9},
    {"day": 2, "home": 10, "away": 26},
    {"day": 3, "home": 10, "away": 26},
    {"day": 4, "home": 10, "away": 26},
    {"day": 5, "home": 27, "away": 10},
    {"day": 6, "home": 27, "away": 10},
    {"day": 7, "home": 27, "away": 10},
    {"day": 1, "home": 11, "away": 23},
    {"day": 2, "home": 11, "away": 23},
    {"day": 3, "home": 11, "away": 23},
    {"day": 5, "home": 28, "away": 11},
    {"day": 6, "home": 28, "away": 11},
    {"day": 7, "home": 28, "away": 11},
    {"day": 2, "home": 12, "away": 24},
    {"day": 3, "home": 12, "away": 24},
    {"day": 4, "home": 12, "away": 24},
    {"day": 5, "home": 29, "away": 12},
    {"day": 6, "home": 29, "away": 12},
    {"day": 7, "home": 29, "away": 12},
    {"day": 1, "home": 13, "away": 21},
    {"day": 2, "home": 13, "away": 21},
    {"day": 3, "home": 13, "away": 21},
    {"day": 5, "home": 30, "away": 13},
    {"day": 6, "home": 30, "away": 13},
    {"day": 7, "home": 30, "away": 13},
    {"day": 2, "home": 14, "away": 22},
    {"day": 3, "home": 14, "away": 22},
    {"day": 4, "home": 14, "away": 22},
    {"day": 5, "home": 31, "away": 14},
    {"day": 6, "home": 31, "away": 14},
    {"day": 7, "home": 31, "away": 14},
    {"day": 1, "home": 15, "away": 19},
    {"day": 2, "home": 15, "away": 19},
    {"day": 3, "home": 15, "away": 19},
    {"day": 5, "home": 32, "away": 15},
    {"day": 6, "home": 32, "away": 15},
    {"day": 7, "home": 32, "away": 15},
    {"day": 2, "home": 16, "away": 20},
    {"day": 3, "home": 16, "away": 20},
    {"day": 4, "home": 16, "away": 20},
    {"day": 5, "home": 33, "away": 16},
    {"day": 6, "home": 33, "away": 16},
    {"day": 7, "home": 33, "away": 16},
    {"day": 1, "home": 17, "away": 18},
    {"day": 2, "home": 17, "away": 18},
    {"day": 3, "home": 17, "away": 18},
    {"day": 5, "home": 34, "away": 17},
    {"day": 6, "home": 34, "away": 17},
    {"day": 7, "home": 34, "away": 17},
]


def insert_new_games():
    sorted_games_to_insert = sorted(games_to_insert, key=lambda d: d['day'])
    print("HERE!!!!!", sorted_games_to_insert)
    for game in sorted_games_to_insert:
        day = game['day']
        away = game['away']
        home = game['home']
        write_line_text = f'<GAME day="{day}" time="1905" away="{away}" home="{home}" />\n'
        write_file.writelines(write_line_text)


found_first_game_line = False
for line in base_file.readlines():
    is_schedule_line = re.search('SCHEDULE t', line)
    write_line_text = line
    if is_schedule_line:
        new_schedule_line = re.sub('156', '162', line)
        start_day = re.search(r'start_day="(\d+)"', line)
        new_start_day = int(start_day.group(1)) - day_offset
        new_schedule_line = re.sub(
            r'start_day="(\d+)"', f'start_day="{new_start_day}"', new_schedule_line)
        start_day_of_week = re.search(r'start_day_of_week="(\d+)"', line)
        new_start_day_of_week = int(
            start_day_of_week.group(1)) - (day_offset % 7)
        new_schedule_line = re.sub(
            r'start_day_of_week="(\d+)"', f'start_day_of_week="{new_start_day_of_week}"', new_schedule_line)
        allstar_day = re.search(r'allstar_game_day="(\d+)"', line)
        new_allstar_day = int(allstar_day.group(1)) + day_offset
        new_schedule_line = re.sub(
            r'allstar_game_day="(\d+)"', f'allstar_game_day="{new_allstar_day}"', new_schedule_line)
        print(new_schedule_line)
        write_line_text = new_schedule_line

    is_day_line = re.search('GAME day', line)
    if is_day_line:
        if found_first_game_line is False:
            found_first_game_line = True
            insert_new_games()

        result = re.search(r'day="(\d+)"', line)
        new_day = int(result.group(1)) + day_offset
        new_text = f'day="{new_day}"'
        write_line_text = re.sub(r'day="(\d+)"', new_text, line)
    write_file.writelines(write_line_text)
