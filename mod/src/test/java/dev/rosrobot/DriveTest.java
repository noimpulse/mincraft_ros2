package dev.rosrobot;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;
class DriveTest {
    @Test void motorInputLimits() {
        assertEquals(20,Drive.clamp(100));
        assertEquals(-20,Drive.clamp(-100));
        assertEquals(3.5,Drive.clamp(3.5));
        assertThrows(IllegalArgumentException.class,()->Drive.clamp(Double.NaN));
        assertThrows(IllegalArgumentException.class,()->Drive.clamp(Double.POSITIVE_INFINITY));
    }
}
