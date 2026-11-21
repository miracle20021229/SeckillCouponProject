package com.sky.seckill.service;

import com.sky.entity.SeckillCoupon;
import com.sky.exception.CouponBusinessException;
import com.sky.interceptor.JwtTokenAdminInterceptor;
import com.sky.json.JacksonObjectMapper;
import com.sky.properties.JwtProperties;
import com.sky.seckill.controller.admin.SeckillCouponController;
import com.sky.seckill.service.support.SeckillCouponFinder;
import com.sky.seckill.service.support.SeckillCouponValidator;
import com.sky.vo.SeckillCouponInspectionVO;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.util.ReflectionTestUtils;
import org.springframework.http.converter.json.MappingJackson2HttpMessageConverter;
import org.springframework.test.web.servlet.setup.MockMvcBuilders;

import java.math.BigDecimal;
import java.time.LocalDateTime;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

/** 检查业务边界及Controller返回契约，测试不连接MySQL、Redis或MQ。 */
class SeckillCouponInspectionTests {
    private SeckillCouponFinder finder;
    private SeckillCouponInspectionService service;
    private SeckillCoupon coupon;

    @BeforeEach
    void setUp() {
        finder = mock(SeckillCouponFinder.class);
        service = new SeckillCouponInspectionService(finder, new SeckillCouponValidator());
        coupon = SeckillCoupon.builder().id(103L).name("测试券")
                .thresholdAmount(new BigDecimal("20")).discountAmount(new BigDecimal("5"))
                .totalStock(100).remainingStock(80).status(SeckillCoupon.ENABLED)
                .claimStartTime(LocalDateTime.now().minusDays(1))
                .claimEndTime(LocalDateTime.now().plusDays(1)).build();
        when(finder.getByIdOrThrow(103L)).thenReturn(coupon);
    }

    @Test
    void validSnapshotPassesButDoesNotClaimLiveVerification() {
        SeckillCouponInspectionVO result = service.inspect(103L);
        assertTrue(result.isBasicChecksPassed());
        assertEquals("MYSQL_ACTIVITY_CONFIGURATION", result.getScope());
        assertEquals(3, result.getNotVerified().size());
        assertEquals(80, coupon.getRemainingStock());
        verify(finder, times(1)).getByIdOrThrow(103L);
        verifyNoMoreInteractions(finder);
    }

    @Test
    void disabledFutureActivityReportsTwoIndependentBlockers() {
        coupon.setStatus(SeckillCoupon.DISABLED);
        coupon.setClaimStartTime(LocalDateTime.now().plusHours(1));
        var result = service.inspect(103L);
        assertFalse(result.isBasicChecksPassed());
        assertFalse(check(result, "ENABLED"));
        assertFalse(check(result, "CLAIM_WINDOW"));
        assertTrue(check(result, "CONFIGURATION"));
    }

    @Test
    void impossibleStockAndExhaustedStockAreDifferent() {
        coupon.setRemainingStock(101);
        assertFalse(check(service.inspect(103L), "STOCK_RANGE"));
        coupon.setRemainingStock(0);
        var result = service.inspect(103L);
        assertTrue(check(result, "STOCK_RANGE"));
        assertFalse(check(result, "STOCK_AVAILABLE"));
    }

    @Test
    void usesExistingDiscountValidationAndHandlesMissingDates() {
        coupon.setDiscountAmount(new BigDecimal("21"));
        assertFalse(check(service.inspect(103L), "CONFIGURATION"));
        coupon.setClaimEndTime(null);
        assertFalse(check(service.inspect(103L), "CLAIM_WINDOW"));
    }

    @Test
    void invalidIdNeverReachesPersistenceAndMissingActivityIsNotAValidSnapshot() {
        assertThrows(CouponBusinessException.class, () -> service.inspect(0L));
        verifyNoInteractions(finder);
        when(finder.getByIdOrThrow(404L)).thenThrow(new CouponBusinessException("秒杀券不存在"));
        assertThrows(CouponBusinessException.class, () -> service.inspect(404L));
    }

    @Test
    void httpResponseMatchesAgentContract() throws Exception {
        MockMvc mvc = MockMvcBuilders.standaloneSetup(
                new SeckillCouponController(mock(SeckillCouponAdminService.class), service))
                .setMessageConverters(new MappingJackson2HttpMessageConverter(new JacksonObjectMapper())).build();
        mvc.perform(get("/admin/seckillCoupon/103/inspection"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.code").value(1))
                .andExpect(jsonPath("$.data.activity.id").value(103))
                .andExpect(jsonPath("$.data.basicChecksPassed").value(true))
                .andExpect(jsonPath("$.data.checkedAt").isString())
                .andExpect(jsonPath("$.data.checks[0].code").value("CONFIGURATION"));
    }

    @Test
    void adminInterceptorRejectsUnauthenticatedInspectionBeforeReadingData() throws Exception {
        JwtProperties properties = new JwtProperties();
        properties.setAdminTokenName("token");
        properties.setAdminSecretKey("inspection-test-key-only-not-a-real-credential");
        JwtTokenAdminInterceptor interceptor = new JwtTokenAdminInterceptor();
        ReflectionTestUtils.setField(interceptor, "jwtProperties", properties);
        MockMvc mvc = MockMvcBuilders.standaloneSetup(
                new SeckillCouponController(mock(SeckillCouponAdminService.class), service))
                .addInterceptors(interceptor).build();
        mvc.perform(get("/admin/seckillCoupon/103/inspection")).andExpect(status().isUnauthorized());
        verifyNoInteractions(finder);
    }

    private boolean check(SeckillCouponInspectionVO result, String code) {
        return result.getChecks().stream().filter(c -> c.code().equals(code)).findFirst().orElseThrow().passed();
    }
}
