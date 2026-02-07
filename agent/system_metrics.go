package main

import (
	"fmt"
	"net"
	"os"
	"os/exec"
	"runtime"
	"strconv"
	"strings"
)

// ==================== System Information ====================

// GetHostname returns the system hostname
func GetHostname() string {
	name, err := os.Hostname()
	if err != nil {
		return "unknown"
	}
	return name
}

// GetIPAddresses returns all non-loopback IPv4 addresses
func GetIPAddresses() []string {
	var ips []string
	ifaces, err := net.Interfaces()
	if err != nil {
		return ips
	}
	for _, iface := range ifaces {
		if iface.Flags&net.FlagLoopback != 0 || iface.Flags&net.FlagUp == 0 {
			continue
		}
		addrs, err := iface.Addrs()
		if err != nil {
			continue
		}
		for _, addr := range addrs {
			if ipnet, ok := addr.(*net.IPNet); ok && ipnet.IP.To4() != nil {
				ips = append(ips, ipnet.IP.String())
			}
		}
	}
	return ips
}

// GetOSInfo returns OS name, kernel version, architecture, distro id and version
func GetOSInfo() map[string]string {
	info := map[string]string{
		"os":             "Linux",
		"kernel":         "",
		"arch":           runtime.GOARCH,
		"distro_id":      "",
		"distro_version": "",
		"pkg_manager":    "",
	}

	data, err := os.ReadFile("/etc/os-release")
	if err == nil {
		for _, line := range strings.Split(string(data), "\n") {
			if strings.HasPrefix(line, "PRETTY_NAME=") {
				info["os"] = strings.Trim(strings.TrimPrefix(line, "PRETTY_NAME="), "\"")
			}
			if strings.HasPrefix(line, "ID=") {
				info["distro_id"] = strings.Trim(strings.TrimPrefix(line, "ID="), "\"")
			}
			if strings.HasPrefix(line, "VERSION_ID=") {
				info["distro_version"] = strings.Trim(strings.TrimPrefix(line, "VERSION_ID="), "\"")
			}
		}
	}

	if info["distro_id"] == "" {
		rhData, err := os.ReadFile("/etc/redhat-release")
		if err == nil {
			content := strings.ToLower(string(rhData))
			if strings.Contains(content, "centos") {
				info["distro_id"] = "centos"
			} else if strings.Contains(content, "red hat") {
				info["distro_id"] = "rhel"
			}
		}
	}

	if _, err := exec.LookPath("apt-get"); err == nil {
		info["pkg_manager"] = "apt"
	} else if _, err := exec.LookPath("dnf"); err == nil {
		info["pkg_manager"] = "dnf"
	} else if _, err := exec.LookPath("yum"); err == nil {
		info["pkg_manager"] = "yum"
	}

	out, err := exec.Command("uname", "-r").Output()
	if err == nil {
		info["kernel"] = strings.TrimSpace(string(out))
	}

	return info
}

// ==================== CPU / Memory / Disk ====================

// GetCPUCores returns the number of CPU cores
func GetCPUCores() int {
	return runtime.NumCPU()
}

// GetCPUUsage returns CPU usage percentage (simplified, single sample)
func GetCPUUsage() int {
	read := func() (idle, total uint64) {
		data, err := os.ReadFile("/proc/stat")
		if err != nil {
			return 0, 0
		}
		lines := strings.Split(string(data), "\n")
		if len(lines) == 0 {
			return 0, 0
		}
		fields := strings.Fields(lines[0])
		if len(fields) < 5 {
			return 0, 0
		}
		var vals []uint64
		for _, f := range fields[1:] {
			v, _ := strconv.ParseUint(f, 10, 64)
			vals = append(vals, v)
		}
		var t uint64
		for _, v := range vals {
			t += v
		}
		if len(vals) >= 4 {
			return vals[3], t
		}
		return 0, t
	}

	idle1, total1 := read()
	exec.Command("sleep", "0.2").Run()
	idle2, total2 := read()

	idleDelta := float64(idle2 - idle1)
	totalDelta := float64(total2 - total1)
	if totalDelta == 0 {
		return 0
	}
	return int(100.0 * (1.0 - idleDelta/totalDelta))
}

// GetMemoryInfo returns total and used memory in MB
func GetMemoryInfo() (total, used int) {
	data, err := os.ReadFile("/proc/meminfo")
	if err != nil {
		return 0, 0
	}
	var memTotal, memAvailable int64
	for _, line := range strings.Split(string(data), "\n") {
		fields := strings.Fields(line)
		if len(fields) < 2 {
			continue
		}
		val, _ := strconv.ParseInt(fields[1], 10, 64)
		switch fields[0] {
		case "MemTotal:":
			memTotal = val
		case "MemAvailable:":
			memAvailable = val
		}
	}
	totalMB := int(memTotal / 1024)
	usedMB := int((memTotal - memAvailable) / 1024)
	return totalMB, usedMB
}

// GetDiskInfo returns total and used disk in GB for root partition
func GetDiskInfo() (total, used int) {
	out, err := exec.Command("df", "-BG", "/").Output()
	if err != nil {
		return 0, 0
	}
	lines := strings.Split(string(out), "\n")
	if len(lines) < 2 {
		return 0, 0
	}
	fields := strings.Fields(lines[1])
	if len(fields) < 4 {
		return 0, 0
	}
	parseG := func(s string) int {
		s = strings.TrimSuffix(s, "G")
		v, _ := strconv.Atoi(s)
		return v
	}
	return parseG(fields[1]), parseG(fields[2])
}

// ==================== Load / Uptime ====================

// GetLoadAvg returns load average string
func GetLoadAvg() string {
	data, err := os.ReadFile("/proc/loadavg")
	if err != nil {
		return "0, 0, 0"
	}
	fields := strings.Fields(string(data))
	if len(fields) >= 3 {
		return fmt.Sprintf("%s, %s, %s", fields[0], fields[1], fields[2])
	}
	return "0, 0, 0"
}

// GetUptime returns human-readable uptime
func GetUptime() string {
	out, err := exec.Command("uptime", "-p").Output()
	if err != nil {
		return "unknown"
	}
	return strings.TrimSpace(string(out))
}

// ==================== Heartbeat Aggregator ====================

// CollectHeartbeat gathers all system metrics into a HeartbeatData
func CollectHeartbeat() HeartbeatData {
	memTotal, memUsed := GetMemoryInfo()
	diskTotal, diskUsed := GetDiskInfo()
	return HeartbeatData{
		CPUUsage:         GetCPUUsage(),
		MemoryUsed:       memUsed,
		MemoryTotal:      memTotal,
		DiskUsed:         diskUsed,
		DiskTotal:        diskTotal,
		LoadAvg:          GetLoadAvg(),
		Uptime:           GetUptime(),
		IPAddresses:      GetIPAddresses(),
		CPUCores:         GetCPUCores(),
		DetectedSoftware: DetectAllSoftware(),
	}
}
