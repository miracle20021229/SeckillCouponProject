package com.sky.controller.user;

import com.sky.mapper.UserMapper;
import com.sky.service.UserTokenService;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;
import org.springframework.context.annotation.AnnotationConfigApplicationContext;
import org.springframework.core.env.MapPropertySource;

import java.util.Map;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mock;

class LocalTestLoginControllerTest {
    @ParameterizedTest
    @ValueSource(strings = {"dev", "cloud", "ha", "cloud,local-test", "ha,local-test", "dev,local-test"})
    void exposesLoginOnlyForLocalTestOutsideCloudAndHa(String profiles) {
        try (var context = new AnnotationConfigApplicationContext()) {
            context.getEnvironment().setActiveProfiles(profiles.split(","));
            context.getEnvironment().getPropertySources().addFirst(new MapPropertySource(
                    "test", Map.of("LOCAL_TEST_PASSWORD", "test-only")));
            context.registerBean(UserMapper.class, () -> mock(UserMapper.class));
            context.registerBean(UserTokenService.class, () -> mock(UserTokenService.class));
            context.register(LocalTestLoginController.class);
            context.refresh();

            assertEquals(profiles.equals("dev,local-test") ? 1 : 0,
                    context.getBeansOfType(LocalTestLoginController.class).size());
        }
    }
}
