package com.sky.seckill.service;

import com.sky.dto.SeckillCouponDTO;
import com.sky.entity.SeckillCoupon;
import com.sky.exception.CouponBusinessException;
import com.sky.seckill.service.support.SeckillCouponFinder;
import com.sky.seckill.service.support.SeckillCouponValidator;
import com.sky.vo.SeckillCouponInspectionVO;
import com.sky.vo.SeckillCouponInspectionVO.Check;
import com.sky.vo.SeckillCouponVO;
import org.springframework.beans.BeanUtils;
import org.springframework.stereotype.Service;

import java.time.LocalDateTime;
import java.time.ZoneId;
import java.util.ArrayList;
import java.util.List;

/**
 * 流程Agent-1：同步读取一次MySQL活动，执行基础规则检查并返回证据。
 * 不开启写事务，不访问Redis/MQ，不调用会变更治理状态的对账、修复、结算入口。
 */
@Service
public class SeckillCouponInspectionService {
    private final SeckillCouponFinder finder;
    private final SeckillCouponValidator validator;

    public SeckillCouponInspectionService(SeckillCouponFinder finder, SeckillCouponValidator validator) {
        this.finder = finder;
        this.validator = validator;
    }

    public SeckillCouponInspectionVO inspect(Long couponId) {
        if (couponId == null || couponId <= 0) {
            throw new CouponBusinessException("秒杀券ID必须大于0");
        }
        SeckillCoupon coupon = finder.getByIdOrThrow(couponId);
        LocalDateTime now = LocalDateTime.now();
        List<Check> checks = new ArrayList<>();

        // 复用管理端新增/修改使用的规则，Python和模型不再维护另一套金额及日期判断。
        SeckillCouponDTO parameters = new SeckillCouponDTO();
        BeanUtils.copyProperties(coupon, parameters);
        try {
            validator.validateForSave(parameters);
            checks.add(new Check("CONFIGURATION", true, "活动基础参数符合现有业务规则"));
        } catch (CouponBusinessException ex) {
            checks.add(new Check("CONFIGURATION", false, ex.getMessage()));
        }

        boolean enabled = SeckillCoupon.ENABLED.equals(coupon.getStatus());
        checks.add(new Check("ENABLED", enabled,
                enabled ? "活动已启用" : "活动未启用或状态值无效"));

        Integer stock = coupon.getRemainingStock();
        Integer total = coupon.getTotalStock();
        boolean stockValid = stock != null && total != null && total > 0 && stock >= 0 && stock <= total;
        checks.add(new Check("STOCK_RANGE", stockValid,
                stockValid ? "MySQL剩余库存位于合法范围" : "MySQL库存为空或超出合法范围"));
        boolean available = stockValid && stock > 0;
        checks.add(new Check("STOCK_AVAILABLE", available,
                available ? "MySQL快照中仍有剩余库存" : "MySQL快照未显示有效可用库存"));

        LocalDateTime start = coupon.getClaimStartTime();
        LocalDateTime end = coupon.getClaimEndTime();
        boolean inWindow = start != null && end != null && !now.isBefore(start) && now.isBefore(end);
        String timeMessage = inWindow ? "处于领取时间内" : "领取时间配置缺失或无效";
        if (!inWindow && start != null && end != null && start.isBefore(end)) {
            timeMessage = now.isBefore(start) ? "活动尚未开始" : "活动已经结束";
        }
        checks.add(new Check("CLAIM_WINDOW", inWindow, timeMessage));

        // VO排除创建人等内部字段；检查时间与范围随证据传给Agent，避免推断成上线验收。
        SeckillCouponVO activity = new SeckillCouponVO();
        BeanUtils.copyProperties(coupon, activity);
        return SeckillCouponInspectionVO.builder()
                .activity(activity)
                .checkedAt(now)
                .timeZone(ZoneId.systemDefault().getId())
                .scope("MYSQL_ACTIVITY_CONFIGURATION")
                .basicChecksPassed(checks.stream().allMatch(Check::passed))
                .checks(checks)
                .notVerified(List.of("实际抢券及最终发券结果", "Redis与MySQL最终一致性", "并发性能与上线容量"))
                .build();
    }
}
