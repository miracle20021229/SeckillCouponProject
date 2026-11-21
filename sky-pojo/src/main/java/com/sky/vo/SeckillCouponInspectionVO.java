package com.sky.vo;

import lombok.Builder;
import lombok.Data;

import java.io.Serializable;
import java.time.LocalDateTime;
import java.util.List;

/**
 * 给管理端与Agent共享的只读证据：活动快照、规则结果及检查范围。
 */
@Data
@Builder
public class SeckillCouponInspectionVO implements Serializable {
    private static final long serialVersionUID = 1L;

    private SeckillCouponVO activity;
    private LocalDateTime checkedAt;
    private String timeZone;
    private String scope;
    private boolean basicChecksPassed;
    private List<Check> checks;
    private List<String> notVerified;

    /** passed只表示该项静态规则成立，不代表实际抢券成功。 */
    public record Check(String code, boolean passed, String message) implements Serializable {
    }
}
