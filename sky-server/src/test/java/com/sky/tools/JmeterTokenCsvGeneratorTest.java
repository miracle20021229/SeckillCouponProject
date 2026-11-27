package com.sky.tools;

import com.sky.constant.JwtClaimsConstant;
import com.sky.utils.JwtUtil;
import io.jsonwebtoken.Claims;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.condition.EnabledIfSystemProperty;
import org.yaml.snakeyaml.Yaml;

import java.io.BufferedWriter;
import java.io.IOException;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.nio.file.AtomicMoveNotSupportedException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;

import static org.junit.jupiter.api.Assertions.assertEquals;

/**
 * 为本地JMeter压测生成“一名用户对应一个JWT”的CSV。
 *
 * <p>调用方：JUnit手动测试；被调用方：MySQL只读查询、JwtUtil同步签名、CSV文件写入。</p>
 * <p>数据交接：数据库user.id -> JWT的userId声明 -> authentication列。</p>
 * <p>事务边界：数据库连接只读且不修改数据；CSV先写临时文件，完整成功后再同步替换正式文件。</p>
 */
@EnabledIfSystemProperty(named = "generateJmeterTokens", matches = "true")
class JmeterTokenCsvGeneratorTest {

    private static final int EXPECTED_USER_COUNT = 1200;
    private static final long USER_TOKEN_TTL_MILLIS = 36_000_000L;
    private static final String SECRET_ENVIRONMENT_NAME = "SKY_JWT_USER_SECRET_KEY";
    private static final String USER_QUERY = """
            SELECT id, openid
            FROM user
            WHERE openid REGEXP '^jmeter_user_[0-9]{6}$'
            ORDER BY openid
            """;

    @Test
    void generateJmeterUserTokenCsv() throws Exception {
        Path repositoryRoot = findRepositoryRoot();
        DatasourceConfiguration datasource = loadDatasource(repositoryRoot);
        String jwtSecret = requiredEnv(SECRET_ENVIRONMENT_NAME);

        List<TestUser> users = loadTestUsers(datasource);
        validateUsers(users);

        Path output = repositoryRoot.resolve("sql/test/generated/jmeter_users_tokens.csv");
        writeTokenCsv(output, users, jwtSecret);

        try (var lines = Files.lines(output, StandardCharsets.UTF_8)) {
            assertEquals(EXPECTED_USER_COUNT + 1L, lines.count());
        }
        System.out.printf("JMeter Token CSV generated: %s, users=%d, ttlHours=%d%n",
                output, users.size(), USER_TOKEN_TTL_MILLIS / 3_600_000L);
    }

    private static List<TestUser> loadTestUsers(DatasourceConfiguration datasource) throws Exception {
        List<TestUser> users = new ArrayList<>(EXPECTED_USER_COUNT);

        // 测试类只读取用户ID，不启动Spring Boot，也不调用微信登录接口。
        try (Connection connection = DriverManager.getConnection(
                datasource.jdbcUrl(), datasource.username(), datasource.password())) {
            connection.setReadOnly(true);
            try (PreparedStatement statement = connection.prepareStatement(USER_QUERY);
                 ResultSet resultSet = statement.executeQuery()) {
                while (resultSet.next()) {
                    users.add(new TestUser(resultSet.getLong("id"), resultSet.getString("openid")));
                }
            }
        }
        return users;
    }

    private static void validateUsers(List<TestUser> users) {
        assertEquals(EXPECTED_USER_COUNT, users.size(), "压测用户数量必须正好为1200");

        Set<Long> userIds = new HashSet<>();
        Set<String> openids = new HashSet<>();
        for (int index = 0; index < users.size(); index++) {
            TestUser user = users.get(index);
            String expectedOpenid = "jmeter_user_%06d".formatted(index + 1);
            assertEquals(expectedOpenid, user.openid(), "压测用户openid必须连续");
            userIds.add(user.id());
            openids.add(user.openid());
        }

        assertEquals(EXPECTED_USER_COUNT, userIds.size(), "压测用户ID不能重复");
        assertEquals(EXPECTED_USER_COUNT, openids.size(), "压测用户openid不能重复");
    }

    private static void writeTokenCsv(Path output, List<TestUser> users, String jwtSecret) throws Exception {
        Files.createDirectories(output.getParent());
        Path temporaryOutput = Files.createTempFile(output.getParent(), "jmeter-tokens-", ".tmp");
        try {
            Set<String> tokens = new HashSet<>();

            try (BufferedWriter writer = Files.newBufferedWriter(temporaryOutput, StandardCharsets.UTF_8)) {
                writer.write("user_id,authentication");
                writer.newLine();

                for (TestUser user : users) {
                    Map<String, Object> claims = new HashMap<>();
                    claims.put(JwtClaimsConstant.USER_ID, user.id());
                    String token = JwtUtil.createJWT(jwtSecret, USER_TOKEN_TTL_MILLIS, claims);

                    // 生成后立即使用同一密钥验签，防止错误密钥或声明生成无效CSV。
                    Claims parsedClaims = JwtUtil.parseJWT(jwtSecret, token);
                    assertEquals(user.id(), Long.valueOf(parsedClaims.get(JwtClaimsConstant.USER_ID).toString()));
                    tokens.add(token);

                    writer.write(Long.toString(user.id()));
                    writer.write(',');
                    writer.write(token);
                    writer.newLine();
                }
            }

            assertEquals(EXPECTED_USER_COUNT, tokens.size(), "每名压测用户必须拥有不同JWT");
            replaceOutputAtomically(temporaryOutput, output);
        } finally {
            Files.deleteIfExists(temporaryOutput);
        }
    }

    private static void replaceOutputAtomically(Path temporaryOutput, Path output) throws IOException {
        try {
            Files.move(temporaryOutput, output,
                    StandardCopyOption.REPLACE_EXISTING, StandardCopyOption.ATOMIC_MOVE);
        } catch (AtomicMoveNotSupportedException ignored) {
            Files.move(temporaryOutput, output, StandardCopyOption.REPLACE_EXISTING);
        }
    }

    @SuppressWarnings("unchecked")
    private static DatasourceConfiguration loadDatasource(Path repositoryRoot) throws IOException {
        Path yamlPath = repositoryRoot.resolve("sky-server/src/main/resources/application-dev.yml");
        try (InputStream input = Files.newInputStream(yamlPath)) {
            Map<String, Object> root = new Yaml().load(input);
            Map<String, Object> sky = (Map<String, Object>) root.get("sky");
            Map<String, Object> datasource = (Map<String, Object>) sky.get("datasource");

            String host = datasource.get("host").toString();
            String port = datasource.get("port").toString();
            String database = datasource.get("database").toString();
            String username = requiredEnv("MYSQL_USERNAME");
            String password = requiredEnv("MYSQL_PASSWORD");
            String jdbcUrl = "jdbc:mysql://%s:%s/%s?useUnicode=true&characterEncoding=UTF-8&serverTimezone=Asia/Shanghai"
                    .formatted(host, port, database);
            return new DatasourceConfiguration(jdbcUrl, username, password);
        }
    }

    private static String requiredEnv(String name) {
        String value = System.getenv(name);
        if (value == null || value.isBlank()) {
            throw new IllegalStateException("缺少环境变量 " + name);
        }
        return value;
    }

    private static Path findRepositoryRoot() {
        Path current = Path.of("").toAbsolutePath().normalize();
        while (current != null) {
            if (Files.isDirectory(current.resolve("sky-server"))
                    && Files.isDirectory(current.resolve("sql"))) {
                return current;
            }
            current = current.getParent();
        }
        throw new IllegalStateException("无法从当前工作目录定位项目根目录");
    }

    private record TestUser(long id, String openid) {
    }

    private record DatasourceConfiguration(String jdbcUrl, String username, String password) {
    }

}
