package com.sky.service;

import com.sky.constant.JwtClaimsConstant;
import com.sky.entity.User;
import com.sky.properties.JwtProperties;
import com.sky.utils.JwtUtil;
import com.sky.vo.UserLoginVO;
import org.springframework.stereotype.Service;

import java.util.Map;

@Service
public class UserTokenService {
    private final JwtProperties jwtProperties;

    public UserTokenService(JwtProperties jwtProperties) {
        this.jwtProperties = jwtProperties;
    }

    public UserLoginVO issue(User user) {
        Map<String, Object> claims = Map.of(JwtClaimsConstant.USER_ID, user.getId());
        String token = JwtUtil.createJWT(jwtProperties.getUserSecretKey(),
                jwtProperties.getUserTtl(),
                claims);
        return UserLoginVO.builder()
                .id(user.getId())
                .openid(user.getOpenid())
                .token(token)
                .build();
    }
}
