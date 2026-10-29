package com.medicare.auth;

import com.medicare.auth.dto.AuthRequest;
import com.medicare.auth.dto.AuthResponse;
import com.medicare.auth.dto.RegisterRequest;
import com.medicare.auth.model.Role;
import com.medicare.auth.service.AuthService;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

import java.util.Map;

import static org.junit.jupiter.api.Assertions.*;

@SpringBootTest
class AuthServiceApplicationTests {

    @Autowired
    private AuthService authService;

    @Test
    void testRegisterAndLogin() {
        RegisterRequest registerReq = new RegisterRequest(
                "dr_house",
                "password123",
                "Dr. Gregory House",
                "house@medicare.com",
                Role.DOCTOR
        );

        AuthResponse regResp = authService.register(registerReq);
        assertNotNull(regResp.getToken());
        assertEquals("dr_house", regResp.getUsername());
        assertEquals("DOCTOR", regResp.getRole());

        AuthRequest loginReq = new AuthRequest("dr_house", "password123");
        AuthResponse loginResp = authService.login(loginReq);
        assertNotNull(loginResp.getToken());

        Map<String, Object> validation = authService.validateToken("Bearer " + loginResp.getToken());
        assertTrue((Boolean) validation.get("valid"));
        assertEquals("dr_house", validation.get("username"));
        assertEquals("DOCTOR", validation.get("role"));
    }
}
