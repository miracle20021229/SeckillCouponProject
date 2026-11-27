package com.sky.service;

import com.sky.context.BaseContext;
import com.sky.controller.user.OrderController;
import com.sky.handler.GlobalExceptionHandler;
import com.sky.interceptor.JwtTokenUserInterceptor;
import com.sky.properties.JwtProperties;
import com.sky.utils.JwtUtil;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.setup.MockMvcBuilders;
import java.util.Map;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.*;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;
import com.sky.dto.OrdersConfirmDTO;
import com.sky.entity.Orders;
import com.sky.exception.OrderBusinessException;
import com.sky.mapper.OrderMapper;
import com.sky.service.impl.OrderServiceImpl;
import com.sky.websocket.WebSocketServer;
import org.junit.jupiter.api.*;
import org.springframework.test.util.ReflectionTestUtils;
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

class OrderAgentBoundaryTest {
    OrderMapper mapper;
    OrderServiceImpl service;
    WebSocketServer socket;
    @BeforeEach void setup() {
        mapper = mock(OrderMapper.class);
        socket = mock(WebSocketServer.class);
        service = new OrderServiceImpl();
        ReflectionTestUtils.setField(service, "orderMapper", mapper);
        ReflectionTestUtils.setField(service, "webSocketServer", socket);
        BaseContext.setCurrentId(1L);
    }
    @AfterEach void cleanup() { BaseContext.removeCurrentId(); }
    Orders order(long user, int status) {
        return Orders.builder().id(10L).userId(user).status(status).number("12345").build();
    }
    @Test void otherUserCannotCancelOrRemind() {
        when(mapper.getById(10L)).thenReturn(order(2, 2));
        assertThrows(OrderBusinessException.class, () -> service.cancelOrder(10L));
        assertThrows(OrderBusinessException.class, () -> service.remind(10L));
        verify(mapper, never()).cancelForUser(anyLong(), anyLong());
        verifyNoInteractions(socket);
    }
    @Test void pendingPaymentAndPendingAcceptanceCanCancel() {
        for (int status : new int[]{1, 2}) {
            when(mapper.getById(10L)).thenReturn(order(1, status));
            when(mapper.cancelForUser(10L, 1L)).thenReturn(1);
            assertDoesNotThrow(() -> service.cancelOrder(10L));
        }
        verify(mapper, times(2)).cancelForUser(10L, 1L);
    }
    @Test void concurrentAcceptanceRejectsCancellation() {
        when(mapper.getById(10L)).thenReturn(order(1, 2), order(1, 3));
        when(mapper.cancelForUser(10L, 1L)).thenReturn(0);
        assertThrows(OrderBusinessException.class, () -> service.cancelOrder(10L));
    }
    @Test void repeatedCancellationDoesNotWrite() {
        when(mapper.getById(10L)).thenReturn(order(1, 6));
        service.cancelOrder(10L);
        verify(mapper, never()).cancelForUser(anyLong(), anyLong());
    }
    @Test void acceptanceCannotOverwriteCancellation() {
        OrdersConfirmDTO dto = new OrdersConfirmDTO(); dto.setId(10L);
        when(mapper.acceptPending(10L)).thenReturn(0);
        assertThrows(OrderBusinessException.class, () -> service.confirm(dto));
        verify(mapper, never()).update(any());
    }
    @Test void ownedActiveOrderCanRemind() {
        when(mapper.getById(10L)).thenReturn(order(1, 2));
        service.remind(10L);
        verify(socket).sendToAllClient(anyString());
    }

    MockMvc http() {
        OrderController controller = new OrderController();
        ReflectionTestUtils.setField(controller, "orderService", service);
        JwtProperties properties = new JwtProperties();
        properties.setUserSecretKey("agent-test-key");
        properties.setUserTokenName("authentication");
        JwtTokenUserInterceptor interceptor = new JwtTokenUserInterceptor();
        ReflectionTestUtils.setField(interceptor, "jwtProperties", properties);
        return MockMvcBuilders.standaloneSetup(controller)
                .setControllerAdvice(new GlobalExceptionHandler()).addInterceptors(interceptor).build();
    }
    @Test void otherUsersJwtCannotCancelOrRemindOverHttp() throws Exception {
        when(mapper.getById(10L)).thenReturn(order(1, 2));
        String token = JwtUtil.createJWT("agent-test-key", 60000, Map.of("userId", 2L));
        MockMvc http = http();
        http.perform(put("/user/order/cancel/10").header("authentication", token))
                .andExpect(status().isOk()).andExpect(jsonPath("$.code").value(0));
        http.perform(get("/user/order/reminder/10").header("authentication", token))
                .andExpect(status().isOk()).andExpect(jsonPath("$.code").value(0));
        assertNull(BaseContext.getCurrentId());
        verify(mapper, never()).cancelForUser(anyLong(), anyLong());
        verifyNoInteractions(socket);
    }
    @Test void invalidJwtIsRejectedAndClearsThreadIdentity() throws Exception {
        http().perform(put("/user/order/cancel/10").header("authentication", "invalid"))
                .andExpect(status().isUnauthorized());
        assertNull(BaseContext.getCurrentId());
        verifyNoInteractions(mapper);
    }
}
