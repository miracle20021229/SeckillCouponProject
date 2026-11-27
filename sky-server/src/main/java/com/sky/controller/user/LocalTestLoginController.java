package com.sky.controller.user;

import com.sky.entity.User;
import com.sky.mapper.UserMapper;
import com.sky.result.Result;
import com.sky.service.UserTokenService;
import com.sky.vo.UserLoginVO;
import lombok.Data;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Profile;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.server.ResponseStatusException;

import javax.servlet.http.HttpServletRequest;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;

@RestController
@Profile("local-test & !cloud & !ha")
public class LocalTestLoginController {
    private final UserMapper users;
    private final UserTokenService tokens;
    private final byte[] password;

    public LocalTestLoginController(UserMapper users, UserTokenService tokens,
                                    @Value("${LOCAL_TEST_PASSWORD}") String password) {
        if (password.trim().isEmpty()) {
            throw new IllegalArgumentException("LOCAL_TEST_PASSWORD is required");
        }
        this.users = users;
        this.tokens = tokens;
        this.password = password.getBytes(StandardCharsets.UTF_8);
    }

    @PostMapping("/dev/test-login")
    public Result<UserLoginVO> login(@RequestBody Credentials credentials, HttpServletRequest request) {
        if (!"127.0.0.1".equals(request.getRemoteAddr())) {
            throw new ResponseStatusException(HttpStatus.FORBIDDEN);
        }
        if (!"loadtest".equals(credentials.getUsername()) || credentials.getPassword() == null
                || !MessageDigest.isEqual(password, credentials.getPassword().getBytes(StandardCharsets.UTF_8))) {
            throw new ResponseStatusException(HttpStatus.UNAUTHORIZED);
        }
        User user = users.getUserByOpenId("local-test:loadtest");
        if (user == null) {
            return Result.error("本地测试账号尚未创建");
        }
        return Result.success(tokens.issue(user));
    }

    @Data
    public static class Credentials {
        private String username;
        private String password;
    }
}
