import random
import math

from pico2d import load_image, load_font, draw_rectangle, get_canvas_width, get_canvas_height
import py_trees

import game_framework
import game_world
import common

# 좀비 달리기 속력: km/h -> 픽셀/초
PIXEL_PER_METER = (10.0 / 0.3)  # 10 pixel 30 cm
RUN_SPEED_KMPH = 10.0  # Km / Hour
RUN_SPEED_MPM = (RUN_SPEED_KMPH * 1000.0 / 60.0)
RUN_SPEED_MPS = (RUN_SPEED_MPM / 60.0)
RUN_SPEED_PPS = (RUN_SPEED_MPS * PIXEL_PER_METER)

# 좀비 애니메이션 속도: 0.5초에 10프레임
TIME_PER_ACTION = 0.5
ACTION_PER_TIME = 1.0 / TIME_PER_ACTION
FRAMES_PER_ACTION = 10

ANIMATION_NAMES = ['Walk', 'Idle']

ARRIVAL_DISTANCE = 10
FLEE_DISTANCE = 200
SCREEN_MARGIN = 50
PATROL_LOCATIONS = (
    (160, 160),
    (1120, 160),
    (1120, 864),
    (160, 864),
)


class IsZombieNumberGreaterThanBoy(py_trees.behaviour.Behaviour):
    def __init__(self, zombie, boy):
        super().__init__(name='IsZombieNumberGreaterThanBoy')
        self.zombie = zombie
        self.boy = boy

    def update(self):
        if self.zombie.ball_count > self.boy.ball_count:
            return py_trees.common.Status.SUCCESS
        return py_trees.common.Status.FAILURE


class IsBoyNumberGreaterThanZombie(py_trees.behaviour.Behaviour):
    def __init__(self, zombie, boy):
        super().__init__(name='IsBoyNumberGreaterThanZombie')
        self.zombie = zombie
        self.boy = boy

    def update(self):
        if self.boy.ball_count > self.zombie.ball_count:
            return py_trees.common.Status.SUCCESS
        return py_trees.common.Status.FAILURE


def move_towards(zombie, target_x, target_y):
    dx = target_x - zombie.x
    dy = target_y - zombie.y
    distance = math.hypot(dx, dy)

    if distance <= ARRIVAL_DISTANCE:
        zombie.x, zombie.y = target_x, target_y
        zombie.speed = 0.0
        zombie.state = 'Idle'
        return True

    zombie.dir = math.atan2(dy, dx)
    zombie.speed = RUN_SPEED_PPS
    zombie.state = 'Walk'
    distance_to_move = zombie.speed * game_framework.frame_time

    if distance_to_move >= distance:
        zombie.x, zombie.y = target_x, target_y
        zombie.speed = 0.0
        zombie.state = 'Idle'
        return True

    zombie.x += math.cos(zombie.dir) * distance_to_move
    zombie.y += math.sin(zombie.dir) * distance_to_move
    return False


class MoveToBoy(py_trees.behaviour.Behaviour):
    def __init__(self, zombie, boy, blackboard):
        super().__init__(name='MoveToBoy')
        self.zombie = zombie
        self.boy = boy
        self.blackboard = blackboard

    def update(self):
        target = (self.boy.x, self.boy.y)
        self.blackboard.target = target
        if move_towards(self.zombie, *target):
            return py_trees.common.Status.SUCCESS
        return py_trees.common.Status.RUNNING


class MoveAwayFromBoy(py_trees.behaviour.Behaviour):
    def __init__(self, zombie, boy, blackboard):
        super().__init__(name='MoveAwayFromBoy')
        self.zombie = zombie
        self.boy = boy
        self.blackboard = blackboard

    def update(self):
        dx = self.zombie.x - self.boy.x
        dy = self.zombie.y - self.boy.y
        distance = math.hypot(dx, dy)
        if distance == 0:
            dx = math.cos(self.zombie.dir)
            dy = math.sin(self.zombie.dir)
        else:
            dx /= distance
            dy /= distance

        target_x = self.zombie.x + dx * FLEE_DISTANCE
        target_y = self.zombie.y + dy * FLEE_DISTANCE
        target_x = max(SCREEN_MARGIN, min(get_canvas_width() - SCREEN_MARGIN, target_x))
        target_y = max(SCREEN_MARGIN, min(get_canvas_height() - SCREEN_MARGIN, target_y))
        self.blackboard.target = (target_x, target_y)
        move_towards(self.zombie, target_x, target_y)
        return py_trees.common.Status.RUNNING


class MoveToDestination(py_trees.behaviour.Behaviour):
    def __init__(self, zombie, blackboard):
        super().__init__(name='MoveToDestination')
        self.zombie = zombie
        self.blackboard = blackboard

    def update(self):
        target_x, target_y = self.blackboard.target
        if move_towards(self.zombie, target_x, target_y):
            return py_trees.common.Status.SUCCESS
        return py_trees.common.Status.RUNNING


class SetPatrolLocation(py_trees.behaviour.Behaviour):
    def __init__(self, zombie, blackboard):
        super().__init__(name='SetPatrolLocation')
        self.zombie = zombie
        self.blackboard = blackboard

    def update(self):
        self.blackboard.target = PATROL_LOCATIONS[self.zombie.patrol_index]
        return py_trees.common.Status.SUCCESS


class AdvancePatrolLocation(py_trees.behaviour.Behaviour):
    def __init__(self, zombie):
        super().__init__(name='AdvancePatrolLocation')
        self.zombie = zombie

    def update(self):
        self.zombie.patrol_index = (
            self.zombie.patrol_index + 1
        ) % len(PATROL_LOCATIONS)
        return py_trees.common.Status.SUCCESS


class Zombie:
    images = None
    font = None
    blackboard_font = None
    marker_image = None

    def load_images(self):
        if Zombie.images is None:
            Zombie.images = {
                name: [load_image(f'./zombie/{name} ({i}).png') for i in range(1, 11)]
                for name in ANIMATION_NAMES
            }
            Zombie.font = load_font('ENCR10B.TTF', 40)
            Zombie.blackboard_font = load_font('ENCR10B.TTF', 20)
            Zombie.marker_image = load_image('hand_arrow.png')

    def __init__(self, x=None, y=None):
        self.load_images()
        self.x = x if x is not None else random.randint(100, get_canvas_width() - 100)
        self.y = y if y is not None else random.randint(100, get_canvas_height() - 100)
        if common.boy is None:
            raise RuntimeError('Create the boy before creating a zombie.')
        self.boy = common.boy
        self.dir = 0.0  # 이동 방향 (라디안)
        self.speed = 0.0
        self.frame = random.randint(0, 9)
        self.state = 'Idle'
        self.ball_count = 0  # 주운 공의 개수
        self.patrol_index = 0

        self.blackboard_writer = py_trees.blackboard.Client(
            name=f'Zombie-{id(self)}-writer',
        )
        self.blackboard_writer.register_key(
            key='target',
            access=py_trees.common.Access.WRITE,
        )
        self.blackboard_reader = py_trees.blackboard.Client(
            name=f'Zombie-{id(self)}-reader',
        )
        self.blackboard_reader.register_key(
            key='target',
            access=py_trees.common.Access.READ,
        )
        self.blackboard_writer.target = PATROL_LOCATIONS[self.patrol_index]

        chase = py_trees.composites.Sequence(
            name='Chase',
            memory=False,
            children=[
                IsZombieNumberGreaterThanBoy(self, self.boy),
                MoveToBoy(self, self.boy, self.blackboard_writer),
            ],
        )
        flee = py_trees.composites.Sequence(
            name='Flee',
            memory=False,
            children=[
                IsBoyNumberGreaterThanZombie(self, self.boy),
                MoveAwayFromBoy(self, self.boy, self.blackboard_writer),
            ],
        )
        patrol = py_trees.composites.Sequence(
            name='Patrol',
            memory=True,
            children=[
                SetPatrolLocation(self, self.blackboard_writer),
                MoveToDestination(self, self.blackboard_reader),
                AdvancePatrolLocation(self),
            ],
        )
        root = py_trees.composites.Selector(
            name='ChaseFleeOrPatrol',
            memory=False,
            children=[chase, flee, patrol],
        )
        self.behaviour_tree = py_trees.trees.BehaviourTree(root)

    def update(self):
        dt = game_framework.frame_time
        self.frame = (self.frame + FRAMES_PER_ACTION * ACTION_PER_TIME * dt) % FRAMES_PER_ACTION
        self.behaviour_tree.tick()

    def draw(self):
        image = Zombie.images[self.state][int(self.frame)]
        if math.cos(self.dir) < 0:  # 왼쪽을 향하고 있으면 좌우 반전
            image.composite_draw(0, 'h', self.x, self.y, 100, 100)
        else:
            image.draw(self.x, self.y, 100, 100)
        Zombie.font.draw(self.x - 10, self.y + 60, f'{self.ball_count}', (0, 0, 255))
        target_x, target_y = self.blackboard_reader.target
        Zombie.marker_image.draw(target_x + 25, target_y - 25)
        draw_rectangle(*self.get_bb())

        panel_left = 20
        panel_bottom = get_canvas_height() - 112
        panel_right = 410
        panel_top = get_canvas_height() - 20
        draw_rectangle(
            panel_left, panel_bottom, panel_right, panel_top,
            25, 52, 43, 255, True,
        )
        draw_rectangle(
            panel_left, panel_bottom, panel_right, panel_top,
            95, 145, 117, 255, False,
        )
        Zombie.blackboard_font.draw(
            panel_left + 16,
            panel_top - 30,
            'BLACKBOARD',
            (255, 255, 255),
        )
        Zombie.blackboard_font.draw(
            panel_left + 16,
            panel_bottom + 20,
            f'/target: ({target_x}, {target_y})',
            (255, 255, 255),
        )

    # 바운딩 박스: (left, bottom, right, top)
    def get_bb(self):
        return self.x - 50, self.y - 50, self.x + 50, self.y + 50

    def handle_collision(self, group, other):
        if group == 'zombie:ball':
            self.ball_count += 1
