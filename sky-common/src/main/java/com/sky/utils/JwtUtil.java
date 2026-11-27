package com.sky.utils;

import io.jsonwebtoken.Claims;
import io.jsonwebtoken.JwtParser;
import io.jsonwebtoken.Jwts;
import io.jsonwebtoken.security.Keys;
import javax.crypto.SecretKey;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.Date;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;


public class JwtUtil {
    private static final ConcurrentMap<String, SecretKey> SIGNING_KEYS = new ConcurrentHashMap<>();
    private static final ConcurrentMap<String, JwtParser> PARSERS = new ConcurrentHashMap<>();

    /**
     * 生成jwt使用Hs256算法, 私匙使用固定秘钥
     * @param secretKey jwt秘钥
     * @param ttlMillis jwt过期时间(毫秒)
     * @param claims    设置的信息
     */
    public static String createJWT(String secretKey, long ttlMillis, Map<String, Object> claims) {
        long expMillis = System.currentTimeMillis() + ttlMillis;
        Date exp = new Date(expMillis);
        return Jwts.builder().claims(claims).signWith(signingKey(secretKey)).expiration(exp).compact();
    }

    /**
     * Token解密
     * @param secretKey jwt秘钥 此秘钥一定要保留好在服务端, 不能暴露出去, 否则sign就可以被伪造, 如果对接多个客户端建议改造成多个
     * @param token     加密后的token
     */
    public static Claims parseJWT(String secretKey, String token) {
        JwtParser parser = PARSERS.computeIfAbsent(secretKey,
                key -> Jwts.parser().verifyWith(signingKey(key)).build());
        return parser.parseSignedClaims(token).getPayload();
    }

    private static SecretKey signingKey(String secretKey) {
        return SIGNING_KEYS.computeIfAbsent(secretKey, JwtUtil::createSigningKey);
    }

    /**
     * 将配置中的字符串秘钥转换为满足HS256长度要求的JDK17标准密钥。
     */
    private static SecretKey createSigningKey(String secretKey) {
        try {
            byte[] keyBytes = MessageDigest.getInstance("SHA-256")
                    .digest(secretKey.getBytes(StandardCharsets.UTF_8));
            return Keys.hmacShaKeyFor(keyBytes);
        } catch (NoSuchAlgorithmException e) {
            throw new IllegalStateException("当前JDK不支持SHA-256", e);
        }
    }

}
