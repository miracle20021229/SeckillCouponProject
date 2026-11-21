-- 本地压测用户初始化：在现有 sky_take_out.user 表中补齐 1200 个固定用户。
-- 调用方：开发者或本地初始化命令；被调用方：MySQL 8.0。
-- 数据交接：生成固定 openid 和名称；整个补齐过程在一个同步事务中完成。
-- 重复执行时，已存在的 openid 会被跳过，不会删除或覆盖现有用户。

USE `sky_take_out`;

SET SESSION cte_max_recursion_depth = 2000;

START TRANSACTION;

INSERT INTO `user` (`openid`, `name`, `create_time`)
WITH RECURSIVE `sequence_number` (`number`) AS (
    SELECT 1
    UNION ALL
    SELECT `number` + 1
    FROM `sequence_number`
    WHERE `number` < 1200
)
SELECT
    CONCAT('jmeter_user_', LPAD(`sequence_number`.`number`, 6, '0')),
    CONCAT('JMeterUser', LPAD(`sequence_number`.`number`, 6, '0')),
    NOW()
FROM `sequence_number`
WHERE NOT EXISTS (
    SELECT 1
    FROM `user` AS `existing_user`
    WHERE `existing_user`.`openid` = CONCAT(
        'jmeter_user_',
        LPAD(`sequence_number`.`number`, 6, '0')
    )
);

COMMIT;

SELECT COUNT(DISTINCT `openid`) AS `jmeter_user_count`
FROM `user`
WHERE `openid` REGEXP '^jmeter_user_[0-9]{6}$';

SELECT COUNT(*) AS `all_user_count`
FROM `user`;
