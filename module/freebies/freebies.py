from module.base.base import ModuleBase
from module.freebies.battle_pass import BattlePass
from module.freebies.data_key import DataKey
from module.freebies.mail_white import MailWhite
from module.freebies.supply_pack import SupplyPack_250814
from module.logger import logger


class Freebies(ModuleBase):
    def run(self):
        """
        Run all freebie related modules
        """
        if self.config.BattlePass_Collect:
            logger.hr('Battle pass', level=1)
            BattlePass(self.config, self.device).run()

        if self.config.DataKey_Collect:
            logger.hr('Data key', level=1)
            DataKey(self.config, self.device).run()

        logger.hr('Mail', level=1)
        MailWhite(self.config, self.device).run()

        if self.config.SupplyPack_Collect:
            logger.hr('Supply pack', level=1)
            SupplyPack_250814(self.config, self.device).run()

        # 每天检查两次, 避免 00:00 商店刚刷新时扫描失败后要等到次日
        self.config.task_delay(server_update=['00:00', '12:15'])
