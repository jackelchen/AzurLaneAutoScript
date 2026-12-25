from scipy import signal

from module.base.base import ModuleBase
from module.base.button import Button
from module.base.timer import Timer
from module.base.utils import *
from module.exception import CampaignEnd, GameNotRunningError, ScriptEnd
from module.handler.assets import *
from module.logger import logger
from module.ocr.ocr import Ocr
from module.os_handler.assets import CLICK_SAFE_AREA as OS_CLICK_SAFE_AREA
from module.ui_white.assets import POPUP_CANCEL_WHITE, POPUP_CONFIRM_WHITE, POPUP_SINGLE_WHITE

# 低心情出击确认弹窗的正文区域, 例如:
# 第二舰队中「卡辛」「博格」处于低心情状态, 强制出击将降低好感且获得经验减半
LOW_EMOTION_OCR = {
    'cn': Ocr([(350, 305, 880, 345), (350, 345, 880, 385)], lang='cnocr', name='低心情弹窗'),
    'en': Ocr([(350, 305, 880, 345), (350, 345, 880, 385)], lang='cnocr', name='低心情弹窗'),
    'jp': Ocr([(350, 305, 880, 345), (350, 345, 880, 385)], lang='jp', name='低心情弹窗'),
    'tw': Ocr([(350, 305, 880, 345), (350, 345, 880, 385)], lang='tw', name='低心情弹窗'),
}
LOW_EMOTION_KEYWORDS = {
    'cn': ('低心情', '强制出击'),
    'tw': ('低心情', '強制出擊'),
    'jp': ('低機嫌', '強行出撃'),
    'en': ('low spirits', 'morale'),
}

# 「作战委托进行中」信息提示弹窗, 例如:
# 正在进行关卡战争领主的作战委托, 请等待作战委托完成
# 点击「查看委托」可打开作战委托面板, 领取已完成委托的奖励
OS_COMMISSION_OCR = {
    'cn': Ocr([(350, 310, 930, 348), (350, 348, 930, 386)], lang='cnocr', name='作战委托提示'),
    'en': Ocr([(350, 310, 930, 348), (350, 348, 930, 386)], lang='cnocr', name='作战委托提示'),
    'jp': Ocr([(350, 310, 930, 348), (350, 348, 930, 386)], lang='jp', name='作战委托提示'),
    'tw': Ocr([(350, 310, 930, 348), (350, 348, 930, 386)], lang='tw', name='作战委托提示'),
}
OS_COMMISSION_KEYWORDS = {
    'cn': ('作战委托',),
    'tw': ('作戰委託',),
    'jp': ('作戦委託',),
    'en': ('commission',),
}
# 作战委托面板标题区域, 用于确认面板已打开
OS_COMMISSION_TITLE_OCR = {
    'cn': Ocr((260, 128, 680, 178), lang='cnocr', name='作战委托面板'),
    'en': Ocr((260, 128, 680, 178), lang='cnocr', name='作战委托面板'),
    'jp': Ocr((260, 128, 680, 178), lang='jp', name='作战委托面板'),
    'tw': Ocr((260, 128, 680, 178), lang='tw', name='作战委托面板'),
}
# 按钮区域按 1280x720 实测坐标
OS_COMMISSION_CLAIM_AREA = (552, 532, 725, 590)  # 领取奖励按钮(橙色)
OS_COMMISSION_VIEW = Button(
    area=(700, 480, 880, 542), color=(0, 0, 0), button=(700, 480, 880, 542), name='OS_COMMISSION_VIEW')
OS_COMMISSION_CLAIM = Button(
    area=OS_COMMISSION_CLAIM_AREA, color=(0, 0, 0), button=OS_COMMISSION_CLAIM_AREA, name='OS_COMMISSION_CLAIM')
OS_COMMISSION_REWARD_CONFIRM = Button(
    area=(771, 592, 919, 650), color=(0, 0, 0), button=(771, 592, 919, 650), name='OS_COMMISSION_REWARD_CONFIRM')
OS_COMMISSION_PANEL_CLOSE = Button(
    area=(927, 123, 997, 178), color=(0, 0, 0), button=(927, 123, 997, 178), name='OS_COMMISSION_PANEL_CLOSE')


def info_letter_preprocess(image):
    """
    Args:
        image (np.ndarray):

    Returns:
        np.ndarray
    """
    image = image.astype(float)
    image = (image - 64) / 0.75
    image[image > 255] = 255
    image[image < 0] = 0
    image = image.astype('uint8')
    return image


class InfoHandler(ModuleBase):
    """
    Class to handle all kinds of message.
    """
    """
    Info bar
    """

    def info_bar_count(self):
        """
        Detect info bar by the blue lines on the top of it.

        Returns:
            int:
        """
        image = self.image_crop(INFO_BAR_AREA, copy=False)
        line = cv2.reduce(image, 1, cv2.REDUCE_AVG)
        line = color_similarity_2d(line, color=(107, 158, 255))[:, 0]

        parameters = {
            'height': 235,
            'prominence': 50,
            # Blue lines are in a interval of 56
            'distance': 50,
        }
        peaks, _ = signal.find_peaks(line, **parameters)
        return len(peaks)

    def wait_until_info_bar_disappear(self):
        while 1:
            self.device.screenshot()
            if not self.info_bar_count():
                break

    def handle_info_bar(self):
        if self.info_bar_count():
            self.wait_until_info_bar_disappear()
            return True
        else:
            return False

    def ensure_no_info_bar(self, timeout=0.6, skip_first_screenshot=True):
        timeout = Timer(timeout).start()
        handled = False
        while 1:
            if skip_first_screenshot:
                skip_first_screenshot = False
            else:
                self.device.screenshot()

            if self.handle_info_bar():
                handled = True

            # End
            if timeout.reached():
                break

        return handled

    """
    Popup info
    """
    _popup_offset = (3, 30)

    def handle_popup_confirm(self, name='', offset=None, interval=2):
        if offset is None:
            offset = self._popup_offset
        if self.appear(POPUP_CANCEL, offset=offset) \
                and self.appear(POPUP_CONFIRM, offset=offset, interval=interval):
            POPUP_CONFIRM.name = POPUP_CONFIRM.name + '_' + name
            self.device.click(POPUP_CONFIRM)
            POPUP_CONFIRM.name = POPUP_CONFIRM.name[:-len(name) - 1]
            return True
        if self.appear(POPUP_CONFIRM_WHITE, offset=offset, interval=interval):
            POPUP_CONFIRM_WHITE.name = POPUP_CONFIRM_WHITE.name + '_' + name
            self.device.click(POPUP_CONFIRM_WHITE)
            POPUP_CONFIRM_WHITE.name = POPUP_CONFIRM_WHITE.name[:-len(name) - 1]
            return True
        return False

    def handle_popup_cancel(self, name='', offset=None, interval=2):
        if offset is None:
            offset = self._popup_offset
        if self.appear(POPUP_CONFIRM, offset=offset) \
                and self.appear(POPUP_CANCEL, offset=offset, interval=interval):
            POPUP_CANCEL.name = POPUP_CANCEL.name + '_' + name
            self.device.click(POPUP_CANCEL)
            POPUP_CANCEL.name = POPUP_CANCEL.name[:-len(name) - 1]
            return True
        if self.appear(POPUP_CANCEL_WHITE, offset=offset, interval=interval):
            POPUP_CANCEL_WHITE.name = POPUP_CANCEL_WHITE.name + '_' + name
            self.device.click(POPUP_CANCEL_WHITE)
            POPUP_CANCEL_WHITE.name = POPUP_CANCEL_WHITE.name[:-len(name) - 1]
            return True
        return False

    def handle_popup_single(self, name='', offset=None, interval=2):
        if offset is None:
            offset = self._popup_offset
        if self.appear(GET_MISSION, offset=offset, interval=interval):
            prev_name = GET_MISSION.name
            GET_MISSION.name = POPUP_CONFIRM.name + '_' + name
            self.device.click(GET_MISSION)
            GET_MISSION.name = prev_name
            return True

        return False

    def handle_popup_single_white(self, interval=2):
        if self.appear_then_click(POPUP_SINGLE_WHITE, offset=(20, 20), interval=interval):
            return True
        return False

    def popup_interval_clear(self):
        self.interval_clear([
            POPUP_CANCEL, POPUP_CONFIRM,
            POPUP_CANCEL_WHITE, POPUP_CONFIRM_WHITE,
        ])

    _hot_fix_check_wait = Timer(6)

    def handle_urgent_commission(self, drop=None):
        """
        Args:
            drop (DropImage):

        Returns:
            bool:
        """
        appear = self.appear(GET_MISSION, offset=True, interval=2)
        if appear:
            logger.info('Get urgent commission')
            if drop:
                self.handle_info_bar()
                drop.add(self.device.image)
            self.device.click(GET_MISSION)
            self._hot_fix_check_wait.reset()

        # Check game client existence after 3s to 6s
        # Hot fixes will kill AL if you clicked the confirm button
        if self._hot_fix_check_wait.reached():
            self._hot_fix_check_wait.clear()
        if self._hot_fix_check_wait.started() and 3 <= self._hot_fix_check_wait.current_time() <= 6:
            if not self.device.app_is_running():
                logger.error('Detected hot fixes from game server, game died')
                raise GameNotRunningError
            # Use template match without color match due to maintenance popup
            if self.appear(LOGIN_CHECK, offset=(30, 30)):
                logger.warning('Account logged out, '
                               'probably because account kicked by another log in or server maintenance')
                self._hot_fix_check_wait.clear()

        return appear

    def _low_emotion_fleet_index(self, text):
        """
        从弹窗文字中识别低心情的舰队.

        Args:
            text (str): 低心情弹窗的 OCR 结果.

        Returns:
            int: 1 或 2.
        """
        text_lower = text.lower()
        if '第二舰队' in text or '第二艦隊' in text or '第2艦隊' in text or '2nd fleet' in text_lower:
            return 2
        if '第一舰队' in text or '第一艦隊' in text or '第1艦隊' in text or '1st fleet' in text_lower:
            return 1

        # 弹窗中没有舰队编号时, 先按出击舰队设置推断(第一/第二舰队均为舰队槽位)
        order = getattr(self.config, 'Fleet_FleetOrder', None)
        if order == 'fleet1_standby_fleet2_all':
            return 2
        if order == 'fleet1_all_fleet2_standby':
            return 1

        # 再按本次任务最近一次扣心情的舰队推断
        if self.emotion.last_fleet in (1, 2):
            return self.emotion.last_fleet

        # 最后按地图上显示的舰队槽位推断
        index = getattr(self, 'fleet_show_index', 0)
        if index in (1, 2):
            return index
        return 1

    def handle_combat_low_emotion(self):
        """
        处理低心情出击确认弹窗.

        `ignore` 模式下点击确定继续出击.
        其他模式下说明本地心情估算有误: 点击取消, 将该舰队心情记录置 0 并结束当前任务,
        之后由心情控制逻辑延迟任务等待心情恢复.

        Raises:
            ScriptEnd: 非 ignore 模式下识别到低心情弹窗时抛出.

        Returns:
            bool: 是否处理了弹窗.
        """
        if not self.appear(POPUP_CONFIRM, offset=self._popup_offset, interval=2) \
                and not self.appear(POPUP_CANCEL, offset=self._popup_offset, interval=2):
            return False

        if self.emotion.is_ignore:
            result = self.handle_popup_confirm('IGNORE_LOW_EMOTION')
            if result:
                # Avoid clicking AUTO_SEARCH_MAP_OPTION_OFF
                self.interval_reset(AUTO_SEARCH_MAP_OPTION_OFF)
            return result

        # 蓝色确认弹窗有多种, 必须识别正文才能确定是低心情弹窗
        server = self.config.SERVER
        ocr = LOW_EMOTION_OCR.get(server, LOW_EMOTION_OCR['cn'])
        keywords = LOW_EMOTION_KEYWORDS.get(server, LOW_EMOTION_KEYWORDS['cn'])
        try:
            text = ''.join(ocr.ocr(self.device.image))
        except Exception as e:
            logger.warning(f'低心情弹窗识别失败: {e}')
            return False
        if not any(keyword.lower() in text.lower() for keyword in keywords):
            return False

        index = self._low_emotion_fleet_index(text)
        logger.warning(f'识别到低心情弹窗, 舰队: {index}, 内容: {text}')
        logger.warning('本地心情估算有误, 将该队心情记录置 0, 结束当前任务等待心情恢复')
        self.emotion.set_empty(index)
        # 点击取消, 避免低心情强制出击
        for _ in range(3):
            self.device.click(POPUP_CANCEL)
            self.device.sleep(0.5)
            self.device.screenshot()
            if not (self.appear(POPUP_CONFIRM, offset=self._popup_offset)
                    and self.appear(POPUP_CANCEL, offset=self._popup_offset)):
                break
        # 撤退, 避免留在图内反复弹窗; 确认弹窗已消失, 否则撤退流程可能误点确定
        if not (self.appear(POPUP_CONFIRM, offset=self._popup_offset)
                and self.appear(POPUP_CANCEL, offset=self._popup_offset)):
            try:
                self.withdraw()
            except CampaignEnd:
                pass
        raise ScriptEnd('心情控制')

    def _os_commission_claim_enabled(self):
        """
        委托面板的「领取奖励」按钮为橙色, 未完成时的「终止作战」为红色.

        Returns:
            bool: 是否可以领取奖励.
        """
        r, g, b = get_color(self.device.image, OS_COMMISSION_CLAIM_AREA)
        # 橙色 G 高且 B 低; 红色 G 明显更低, 用 G-B 差值区分, 避免误点「终止作战」
        return r > 200 and g > 150 and b < 120 and (g - b) > 50

    def _os_commission_panel_open(self):
        """
        Returns:
            bool: 作战委托面板是否已打开.
        """
        # 先用右上角关闭按钮的红色做廉价判断, 避免每帧都跑 OCR
        r, g, b = get_color(self.device.image, OS_COMMISSION_PANEL_CLOSE.area)
        if not (r > 200 and g < 140 and b < 140):
            return False

        server = self.config.SERVER
        ocr = OS_COMMISSION_TITLE_OCR.get(server, OS_COMMISSION_TITLE_OCR['cn'])
        keywords = OS_COMMISSION_KEYWORDS.get(server, OS_COMMISSION_KEYWORDS['cn'])
        try:
            text = ocr.ocr(self.device.image)
        except Exception as e:
            logger.warning(f'作战委托面板识别失败: {e}')
            return False
        return any(keyword.lower() in text.lower() for keyword in keywords)

    def handle_os_commission_panel(self):
        """
        处理作战委托面板.

        面板直接出现在关卡选择或进入关卡时, 说明该关卡被作战委托占用.
        委托已完成则领取奖励并关闭面板, 未完成则关闭面板后延迟重试.

        Returns:
            bool: 是否处理了面板.
        """
        if not self._os_commission_panel_open():
            return False

        if not self._os_commission_claim_enabled():
            # 未完成时底部按钮为「终止作战」, 关闭面板后等待 5 分钟重新尝试
            logger.info('作战委托尚未完成, 关闭面板并等待 5 分钟后重试')
            self.device.click(OS_COMMISSION_PANEL_CLOSE)
            self.device.sleep(1)
            self.device.screenshot()
            self.config.task_delay(minute=5)
            raise ScriptEnd('作战委托未完成')

        logger.info('领取作战委托奖励')
        self.device.click(OS_COMMISSION_CLAIM)
        self.device.sleep(1.5)
        self.device.screenshot()
        # 合计获得奖励弹窗, 点击确定领取
        self.device.click(OS_COMMISSION_REWARD_CONFIRM)
        self.device.sleep(1.5)
        self.device.screenshot()

        # 关闭作战委托面板, 回到地图
        if self._os_commission_panel_open():
            self.device.click(OS_COMMISSION_PANEL_CLOSE)
            self.device.sleep(1)
            self.device.screenshot()
        return True

    def handle_os_commission_notice(self):
        """
        处理「作战委托进行中」信息提示弹窗.

        作战委托完成后再次进入对应关卡才会弹出此提示, 此时点击「查看委托」
        打开作战委托面板, 再交给 handle_os_commission_panel() 处理.

        Returns:
            bool: 是否处理了弹窗.
        """
        if not self.appear(POPUP_CANCEL, offset=self._popup_offset, interval=2):
            return False

        server = self.config.SERVER
        ocr = OS_COMMISSION_OCR.get(server, OS_COMMISSION_OCR['cn'])
        keywords = OS_COMMISSION_KEYWORDS.get(server, OS_COMMISSION_KEYWORDS['cn'])
        try:
            text = ''.join(ocr.ocr(self.device.image))
        except Exception as e:
            logger.warning(f'作战委托提示识别失败: {e}')
            return False
        if not any(keyword.lower() in text.lower() for keyword in keywords):
            return False

        logger.info(f'作战委托进行中, 打开委托面板处理: {text}')
        self.device.click(OS_COMMISSION_VIEW)
        self.device.sleep(1.5)
        self.device.screenshot()

        if not self._os_commission_panel_open():
            logger.warning('未能打开作战委托面板')
            return True

        self.handle_os_commission_panel()
        return True

    def handle_use_data_key(self):
        if not self.config.USE_DATA_KEY:
            return False

        if not self.appear(POPUP_CONFIRM, offset=self._popup_offset) \
                and not self.appear(POPUP_CANCEL, offset=self._popup_offset, interval=2):
            return False

        if self.appear(USE_DATA_KEY, offset=(20, 20)):
            # enable USE_DATA_KEY_NOTIFIED
            for _ in self.loop():
                enabled = self.image_color_count(
                    USE_DATA_KEY_NOTIFIED, color=(140, 207, 66), threshold=75, count=10)
                if enabled:
                    break
                if self.appear(USE_DATA_KEY, offset=(20, 20), interval=5):
                    self.device.click(USE_DATA_KEY_NOTIFIED)
                    continue

            self.config.USE_DATA_KEY = False  # Reset on success as task can be stopped before can be recovered

            # click confirm
            # POPUP_CONFIRM from data key page has minor differece from the standard one
            # so we just bind clicking it
            self.interval_clear(USE_DATA_KEY, interval=5)
            for _ in self.loop():
                if not self.appear(USE_DATA_KEY, offset=(20, 20)):
                    break
                if self.appear(USE_DATA_KEY, offset=(20, 20), interval=5):
                    self.device.click(POPUP_CONFIRM)
                    continue

            return True

        return False

    def handle_vote_popup(self):
        """
        Dismiss vote pop-ups.

        Returns:
            bool:
        """
        # Vote popups are removed in 2023
        # return self.appear_then_click(VOTE_CANCEL, offset=(20, 20), interval=2)
        return False

    def handle_get_skin(self):
        """
        Returns:
            bool:
        """
        return self.appear_then_click(GET_SKIN, offset=(20, 20), interval=2)

    def handle_get_items_ship(self, drop=None):
        """
        2026.06.12 added different GET_ITEMS popup when getting ship

        Args:
            drop (DropImage):

        Returns:
            bool:
        """
        if self.appear(GET_ITEMS_SHIP_1, offset=5, interval=2):
            if drop:
                drop.handle_add(self)
            self.device.click(GET_ITEMS_SHIP_1)
            return True

        return False

    """
    Guild popup info
    """

    def handle_guild_popup_confirm(self):
        if self.appear(GUILD_POPUP_CANCEL, offset=self._popup_offset) \
                and self.appear(GUILD_POPUP_CONFIRM, offset=self._popup_offset, interval=2):
            self.device.click(GUILD_POPUP_CONFIRM)
            return True

        return False

    def handle_guild_popup_cancel(self):
        if self.appear(GUILD_POPUP_CONFIRM, offset=self._popup_offset) \
                and self.appear(GUILD_POPUP_CANCEL, offset=self._popup_offset, interval=2):
            self.device.click(GUILD_POPUP_CANCEL)
            return True

        return False

    """
    Mission popup info
    """

    def handle_mission_popup_go(self):
        if self.appear(MISSION_POPUP_ACK, offset=self._popup_offset) \
                and self.appear(MISSION_POPUP_GO, offset=self._popup_offset, interval=2):
            self.device.click(MISSION_POPUP_GO)
            return True

        return False

    def handle_mission_popup_ack(self):
        if self.appear(MISSION_POPUP_GO, offset=self._popup_offset) \
                and self.appear(MISSION_POPUP_ACK, offset=self._popup_offset, interval=2):
            self.device.click(MISSION_POPUP_ACK)
            return True

        return False

    """
    Story
    """
    story_popup_timeout = Timer(10, count=20)
    map_has_clear_mode = False  # Will be override in fast_forward.py
    map_is_threat_safe = False

    _story_confirm = Timer(0.5, count=1)
    _story_option_timer = Timer(2)
    _story_option_record = 0
    _story_option_confirm = Timer(0.3, count=0)

    def _story_option_buttons(self):
        """
        Returns:
            list[Button]: List of story options, from upper to bottom. If no option found, return an empty list.
        """
        # Area to detect the options, should include at least 3 options.
        story_option_area = (730, 188, 1140, 480)
        # Background color of the left part of the option.
        story_option_color = (99, 121, 156)
        image = color_similarity_2d(self.image_crop(story_option_area, copy=False), color=story_option_color) > 225
        x_count = np.where(np.sum(image, axis=0) > 40)[0]
        if not len(x_count):
            return []
        x_min, x_max = np.min(x_count), np.max(x_count)

        parameters = {
            # Option is 300`320px x 50~52px.
            'height': 280,
            'width': 45,
            'distance': 50,
            # Chooses the relative height at which the peak width is measured as a percentage of its prominence.
            # 1.0 calculates the width of the peak at its lowest contour line,
            # while 0.5 evaluates at half the prominence height.
            # Must be at least 0.
            'rel_height': 5,
        }
        y_count = np.sum(image, axis=1)
        peaks, properties = signal.find_peaks(y_count, **parameters)
        buttons = []
        total = len(peaks)
        if not total:
            return []
        for n, bases in enumerate(zip(properties['left_bases'], properties['right_bases'])):
            area = (x_min, bases[0], x_max, bases[1])
            area = area_pad(area_offset(area, offset=story_option_area[:2]), pad=5)
            buttons.append(
                Button(area=area, color=story_option_color, button=area, name=f'STORY_OPTION_{n + 1}_OF_{total}'))

        return buttons

    def _story_option_buttons_2(self):
        """
        Returns:
            list[Button]: List of story options, from upper to bottom. If no option found, return an empty list.
        """
        # Area to detect the options, should include at least 3 options.
        story_option_area = (330, 135, 980, 555)
        story_detect_area = (330, 135, 355, 555)
        story_option_color = (247, 247, 247)

        image = color_similarity_2d(self.image_crop(story_detect_area, copy=False), color=story_option_color)
        cv2.morphologyEx(image, cv2.MORPH_CLOSE, kernel=np.ones((5, 5), dtype=np.uint8), dst=image)
        line = cv2.reduce(image, 1, cv2.REDUCE_AVG).flatten()
        line[line < 200] = 0
        line[line >= 200] = 255

        parameters = {
            # Option is 300`320px x 50~52px.
            'height': 200,
            'width': 40,
            'distance': 40,
            # Chooses the relative height at which the peak width is measured as a percentage of its prominence.
            # 1.0 calculates the width of the peak at its lowest contour line,
            # while 0.5 evaluates at half the prominence height.
            # Must be at least 0.
            # rel_height is about 240 / 48
            'rel_height': 4,
        }
        peaks, properties = signal.find_peaks(line, **parameters)
        buttons = []
        total = len(peaks)
        if not total:
            return []
        for n, bases in enumerate(zip(properties['left_bases'], properties['right_bases'])):
            area = (
                story_option_area[0], story_option_area[1] + bases[0],
                story_option_area[2], story_option_area[1] + bases[1],
            )
            area = area_pad(area, pad=5)
            buttons.append(
                Button(area=area, color=story_option_color, button=area, name=f'STORY_OPTION_{n + 1}_OF_{total}'))

        return buttons

    def _is_story_black(self):
        color = get_color(self.device.image, area=STORY_LETTER_BLACK.area)
        # Story with dark background and a few rows of letters
        # STORY_LETTER_BLACK.color is (16, 20, 16)
        if color_similar(color, STORY_LETTER_BLACK.color, threshold=10):
            return True
        # Story with black and a few rows of letters
        if color_similar(color, (0, 0, 0), threshold=10):
            return True

        return False

    def _continuous_story_skip(self):
        """
        Check if the last two clicks were both STORY_SKIP.

        Consecutive STORY_SKIP clicks mean the story did not disappear after
        being skipped once, which usually happens when several stories are
        played one after another.

        Returns:
            bool:
        """
        history = tuple(self.device.click_record)
        name = str(STORY_SKIP)
        if len(history) < 2:
            return False
        return history[-1] == name and history[-2] == name

    def _handle_story_variant_click(self, cause=None):
        """
        If clicking too many STORY_SKIP but story did not get skipped, click STORY_SKIP_CENTER instead
        which is usually because a mandatory story that cannot be skipped
        """
        if self._continuous_story_skip():
            if cause is not None:
                logger.info(f'Story variant click {cause} -> {STORY_SKIP_CENTER}')
            else:
                logger.info(f'Story variant click -> {STORY_SKIP_CENTER}')
            self.device.click(STORY_SKIP_CENTER)
            return True
        return False

    def story_skip(self, drop=None):
        """
        2023.09.14 Story options changed with big white options in the middle,
            Check STORY_SKIP_3 but click the original STORY_SKIP.
        """
        if self.story_popup_timeout.started() and not self.story_popup_timeout.reached():
            if self.handle_popup_confirm('STORY_SKIP'):
                self.story_popup_timeout = Timer(10)
                self.interval_reset(STORY_SKIP_3)
                self.interval_reset(STORY_LETTERS_ONLY)
                return True
        if self._is_story_black():
            if self.appear_then_click(STORY_LETTERS_ONLY, offset=(20, 20), interval=2):
                self.story_popup_timeout.reset()
                return True
        if self._story_option_timer.reached() and self.appear(STORY_SKIP_3, offset=(20, 20), interval=0):
            options = self._story_option_buttons_2()
            options_count = len(options)
            logger.attr('Story_options', options_count)
            if not options_count:
                self._story_option_record = 0
                self._story_option_confirm.reset()
            elif options_count == self._story_option_record:
                if self._story_option_confirm.reached():
                    try:
                        select = options[self.config.STORY_OPTION]
                    except IndexError:
                        select = options[0]
                    self.device.click(select)
                    self._story_option_timer.reset()
                    self.story_popup_timeout.reset()
                    self.interval_reset(STORY_SKIP_3)
                    self.interval_reset(STORY_LETTERS_ONLY)
                    self._story_option_record = 0
                    self._story_option_confirm.reset()
                    return True
            else:
                self._story_option_record = options_count
                self._story_option_confirm.reset()
        if self.appear(STORY_SKIP_3, offset=(20, 20), interval=2):
            # Confirm it's story
            # When story play speed is Very Fast, Alas clicked story skip but story disappeared
            # This click will interrupt auto search
            self.interval_reset([STORY_SKIP_3])
            if self._story_confirm.reached():
                if drop:
                    drop.handle_add(self, before=2)
                if self.config.STORY_ALLOW_SKIP:
                    if self._handle_story_variant_click(cause=STORY_SKIP_3):
                        pass
                    else:
                        logger.info(f'{STORY_SKIP_3} -> {STORY_SKIP}')
                        self.device.click(STORY_SKIP)
                else:
                    if self._handle_story_variant_click(cause=STORY_SKIP_3):
                        pass
                    else:
                        logger.info(f'{STORY_SKIP_3} -> {OS_CLICK_SAFE_AREA}')
                        self.device.click(OS_CLICK_SAFE_AREA)
                self._story_confirm.reset()
                self.story_popup_timeout.reset()
                return True
            else:
                self.interval_clear(STORY_SKIP_3)
        else:
            self._story_confirm.reset()
        if self.appear_then_click(STORY_CLOSE, offset=(10, 10), interval=2):
            self.story_popup_timeout.reset()
            return True

        return False

    def story_skip_interval_clear(self):
        self.interval_clear(STORY_SKIP_3)
        self.interval_clear(STORY_LETTERS_ONLY)

    def handle_story_skip(self, drop=None):
        # Rerun events in clear mode but still have stories.
        # No stories in clear mode
        # but B3/D3 still have stories til threat safe
        # No more stories at threat safe
        if self.map_is_threat_safe and self.config.Campaign_Event != 'event_20201012_cn':
            return False

        return self.story_skip(drop=drop)

    def ensure_no_story(self, skip_first_screenshot=True):
        logger.info('Ensure no story')
        story_timer = Timer(3, count=6).start()
        while 1:
            if skip_first_screenshot:
                skip_first_screenshot = False
            else:
                self.device.screenshot()

            if self.story_skip():
                story_timer.reset()

            if story_timer.reached():
                break

    def handle_map_after_combat_story(self):
        if not self.config.MAP_HAS_MAP_STORY:
            return False

        self.ensure_no_story()

    """
    Game tips
    """

    def handle_game_tips(self):
        """
        Returns:
            bool: If handled
        """
        if self.appear(GAME_TIPS, offset=(20, 20), interval=2) and self.image_color_count(
                GAME_TIPS.button, color=(40, 40, 40), threshold=15, count=50):
            self.device.click(GAME_TIPS)
            return True
        if self.appear(GAME_TIPS3, offset=(20, 20), interval=2) and self.image_color_count(
                GAME_TIPS3.button, color=(40, 40, 40), threshold=15, count=50):
            self.device.click(GAME_TIPS)
            return True
        if self.appear(GAME_TIPS4, offset=(20, 20), interval=2) and self.image_color_count(
                GAME_TIPS4.button, color=(40, 40, 40), threshold=15, count=50):
            self.device.click(GAME_TIPS)
            return True

        return False

    """
    Manjuu loading
    """

    def manjuu_count(self):
        """
        detect manjuu count by template matching
        Returns:
            int: Number of manjuu
        """
        image = self.image_crop(MANJUU_AREA, copy=False)
        # Default 0.85 will not work for manjuu, because the face will be stretched
        # and shrinked, so the template will not match.
        # Use 0.8 to match the deformed face.
        buttons = TEMPLATE_MANJUU.match_multi(image, similarity=0.8, name='INFO_MANJUU')
        return len(buttons)

    def wait_until_manjuu_disappear(self):
        """
        Wait until manjuu loading disappear.
        """
        # Abuse of notation. Template do not have readable name, so add string here.
        self.device.stuck_record_add('TEMPLATE_MANJUU')
        timer = Timer(1.5, count=3).start()
        while 1:
            self.device.screenshot()
            if self.manjuu_count():
                timer.reset()
            else:
                if timer.reached():
                    logger.info(f'Manjuu disappeared')
                    break
    
    def handle_manjuu(self):
        """
        Handle manjuu loading.
        Returns:
            bool: If handled
        """
        count = self.manjuu_count()
        if count > 2:
            logger.info(f'Manjuu count: {count}, waiting for manjuu to disappear')
            self.wait_until_manjuu_disappear()
            return True
        else:
            return False
