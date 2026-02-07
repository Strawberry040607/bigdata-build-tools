package main

import (
	"log"
	"os"
	"os/exec"
	"path/filepath"
	"regexp"
	"strings"
)

// ==================== Environment Helpers ====================

// readEnvFromProfileD reads an env variable from /etc/profile.d/*.sh files
func readEnvFromProfileD(envKey, fileName string) string {
	// Check environment first
	val := os.Getenv(envKey)
	if val != "" {
		return val
	}

	// Try /etc/profile first (new unified approach)
	data, err := os.ReadFile("/etc/profile")
	if err == nil {
		if v := parseEnvValue(string(data), envKey); v != "" {
			return v
		}
	}

	// Try specific file in /etc/profile.d/ (legacy compat)
	data, err = os.ReadFile("/etc/profile.d/" + fileName)
	if err == nil {
		if v := parseEnvValue(string(data), envKey); v != "" {
			return v
		}
	}

	// Scan all .sh files in /etc/profile.d/ (legacy compat)
	entries, err := os.ReadDir("/etc/profile.d")
	if err == nil {
		for _, e := range entries {
			if !strings.HasSuffix(e.Name(), ".sh") || e.Name() == fileName {
				continue
			}
			data, err := os.ReadFile("/etc/profile.d/" + e.Name())
			if err != nil {
				continue
			}
			if v := parseEnvValue(string(data), envKey); v != "" {
				return v
			}
		}
	}

	return ""
}

// parseEnvValue extracts KEY=VALUE from file content
func parseEnvValue(content, envKey string) string {
	for _, line := range strings.Split(content, "\n") {
		if strings.Contains(line, envKey+"=") && !strings.HasPrefix(strings.TrimSpace(line), "#") {
			parts := strings.SplitN(line, "=", 2)
			if len(parts) == 2 {
				return strings.Trim(strings.TrimSpace(parts[1]), "\"'")
			}
		}
	}
	return ""
}

// buildDetectEnv returns an env slice with JAVA_HOME injected.
// This is critical for systemd services which don't source /etc/profile.d/.
func buildDetectEnv() []string {
	env := os.Environ()
	javaHome := readEnvFromProfileD("JAVA_HOME", "java_home.sh")
	if javaHome != "" {
		env = append(env, "JAVA_HOME="+javaHome)
		// Also prepend java to PATH so child scripts can find it
		for i, e := range env {
			if strings.HasPrefix(e, "PATH=") {
				env[i] = "PATH=" + javaHome + "/bin:" + strings.TrimPrefix(e, "PATH=")
				break
			}
		}
	}
	return env
}

// runCmdWithJava runs a command with JAVA_HOME injected into the environment
func runCmdWithJava(name string, args ...string) ([]byte, error) {
	cmd := exec.Command(name, args...)
	cmd.Env = buildDetectEnv()
	return cmd.CombinedOutput()
}

// ==================== Fallback Version Detection ====================

// versionRegex matches version patterns like 3.5.0, 2.12.18, 1.18.0
var versionRegex = regexp.MustCompile(`(\d+\.\d+\.\d+)`)

// detectVersionFromReleaseFile reads RELEASE or release file in the home directory
func detectVersionFromReleaseFile(homeDir string) string {
	for _, name := range []string{"RELEASE", "release"} {
		data, err := os.ReadFile(filepath.Join(homeDir, name))
		if err != nil {
			continue
		}
		m := versionRegex.FindString(string(data))
		if m != "" {
			return m
		}
	}
	return ""
}

// detectVersionFromJars scans lib/ or jars/ for a jar matching prefix-X.Y.Z.jar
func detectVersionFromJars(homeDir, jarPrefix string) string {
	for _, libDir := range []string{"lib", "jars"} {
		entries, err := os.ReadDir(filepath.Join(homeDir, libDir))
		if err != nil {
			continue
		}
		for _, e := range entries {
			name := e.Name()
			if strings.HasPrefix(name, jarPrefix) && strings.HasSuffix(name, ".jar") {
				rest := strings.TrimPrefix(name, jarPrefix)
				rest = strings.TrimSuffix(rest, ".jar")
				// rest might be "3.5.0" or "3.5.0-hadoop3" etc
				m := versionRegex.FindString(rest)
				if m != "" {
					return m
				}
			}
		}
	}
	return ""
}

// detectVersionFromDirName extracts version from parent directory name
// e.g. /opt/module/spark-3.5.0 -> 3.5.0
func detectVersionFromDirName(homeDir string) string {
	base := filepath.Base(homeDir)
	m := versionRegex.FindString(base)
	return m
}

// fallbackDetectVersion tries multiple strategies to detect version without running commands
func fallbackDetectVersion(homeDir, jarPrefix string) string {
	if homeDir == "" {
		return ""
	}
	// 1. Check RELEASE file
	if v := detectVersionFromReleaseFile(homeDir); v != "" {
		return v
	}
	// 2. Check jar files
	if jarPrefix != "" {
		if v := detectVersionFromJars(homeDir, jarPrefix); v != "" {
			return v
		}
	}
	// 3. Check directory name
	if v := detectVersionFromDirName(homeDir); v != "" {
		return v
	}
	return ""
}

// ==================== Service Status Helpers ====================

// checkProcessRunning checks if a process matching the pattern is running via pgrep -f
func checkProcessRunning(pattern string) bool {
	err := exec.Command("pgrep", "-f", pattern).Run()
	return err == nil
}

// checkServiceActive checks if a systemd service is active
func checkServiceActive(names ...string) bool {
	for _, name := range names {
		if exec.Command("systemctl", "is-active", "--quiet", name).Run() == nil {
			return true
		}
	}
	return false
}

// ==================== Software Detectors ====================

// DetectJDK finds installed JDK(s) on the system
func DetectJDK() []DetectedSoftware {
	var results []DetectedSoftware

	javaHome := readEnvFromProfileD("JAVA_HOME", "java_home.sh")

	javaBin := "java"
	if javaHome != "" {
		javaBin = javaHome + "/bin/java"
	}

	out, err := exec.Command(javaBin, "-version").CombinedOutput()
	if err == nil {
		versionOutput := strings.TrimSpace(string(out))
		name := "Java"
		version := ""
		for _, line := range strings.Split(versionOutput, "\n") {
			line = strings.TrimSpace(line)
			if strings.Contains(line, "version") {
				start := strings.Index(line, "\"")
				end := strings.LastIndex(line, "\"")
				if start >= 0 && end > start {
					version = line[start+1 : end]
				}
				if strings.Contains(line, "openjdk") {
					name = "OpenJDK " + version
				} else {
					name = "Java " + version
				}
				break
			}
		}

		installPath := javaHome
		if installPath == "" {
			linkOut, err := exec.Command("readlink", "-f", "/usr/bin/java").Output()
			if err == nil {
				p := strings.TrimSpace(string(linkOut))
				if strings.HasSuffix(p, "/bin/java") {
					installPath = strings.TrimSuffix(p, "/bin/java")
				}
			}
		}

		if version != "" {
			results = append(results, DetectedSoftware{
				Type:        "jdk",
				Name:        name,
				Version:     version,
				InstallPath: installPath,
				EnvVar:      javaHome,
				Status:      "",
			})
		}
	}

	return results
}

// DetectHadoop finds installed Hadoop on the system
func DetectHadoop() []DetectedSoftware {
	var results []DetectedSoftware

	hadoopHome := readEnvFromProfileD("HADOOP_HOME", "hadoop_home.sh")

	hadoopBin := "hadoop"
	if hadoopHome != "" {
		hadoopBin = hadoopHome + "/bin/hadoop"
	}

	version := ""
	out, err := runCmdWithJava(hadoopBin, "version")
	if err == nil {
		versionOutput := strings.TrimSpace(string(out))
		for _, line := range strings.Split(versionOutput, "\n") {
			line = strings.TrimSpace(line)
			if strings.HasPrefix(line, "Hadoop ") {
				version = strings.TrimPrefix(line, "Hadoop ")
				break
			}
		}
	}

	// Fallback: detect version from directory structure (no Java needed)
	if version == "" {
		version = fallbackDetectVersion(hadoopHome, "hadoop-common-")
	}

	if version != "" {
		status := "stopped"
		if checkProcessRunning("org.apache.hadoop.hdfs.server.namenode.NameNode") ||
			checkProcessRunning("org.apache.hadoop.hdfs.server.datanode.DataNode") ||
			checkProcessRunning("org.apache.hadoop.yarn.server.resourcemanager.ResourceManager") ||
			checkProcessRunning("org.apache.hadoop.yarn.server.nodemanager.NodeManager") {
			status = "running"
		}
		results = append(results, DetectedSoftware{
			Type:        "hadoop",
			Name:        "Hadoop " + version,
			Version:     version,
			InstallPath: hadoopHome,
			EnvVar:      hadoopHome,
			Status:      status,
		})
	}

	return results
}

// DetectMySQL finds installed MySQL on the system
func DetectMySQL() []DetectedSoftware {
	var results []DetectedSoftware

	out, err := exec.Command("mysql", "--version").CombinedOutput()
	if err != nil {
		return results
	}

	versionOutput := strings.TrimSpace(string(out))
	version := ""
	for _, part := range strings.Fields(versionOutput) {
		if len(part) > 0 && part[0] >= '0' && part[0] <= '9' && strings.Contains(part, ".") {
			segs := strings.SplitN(part, ".", 3)
			if len(segs) >= 2 {
				version = segs[0] + "." + segs[1]
				if len(segs) >= 3 {
					patch := segs[2]
					for i, c := range patch {
						if c < '0' || c > '9' {
							patch = patch[:i]
							break
						}
					}
					if patch != "" {
						version = segs[0] + "." + segs[1] + "." + patch
					}
				}
			}
			break
		}
	}

	if version == "" {
		return results
	}

	status := "stopped"
	if checkServiceActive("mysql", "mysqld") {
		status = "running"
	}

	results = append(results, DetectedSoftware{
		Type:        "mysql",
		Name:        "MySQL " + version,
		Version:     version,
		InstallPath: "/var/lib/mysql",
		EnvVar:      "",
		Status:      status,
	})
	return results
}

// DetectSpark finds installed Spark on the system
func DetectSpark() []DetectedSoftware {
	var results []DetectedSoftware

	sparkHome := readEnvFromProfileD("SPARK_HOME", "spark_home.sh")

	sparkBin := "spark-submit"
	if sparkHome != "" {
		sparkBin = sparkHome + "/bin/spark-submit"
	}

	version := ""
	out, err := runCmdWithJava(sparkBin, "--version")
	if err == nil || sparkHome != "" {
		versionOutput := string(out)
		for _, line := range strings.Split(versionOutput, "\n") {
			line = strings.TrimSpace(line)
			if strings.Contains(line, "version") {
				idx := strings.Index(line, "version")
				after := strings.TrimSpace(line[idx+len("version"):])
				parts := strings.Fields(after)
				if len(parts) > 0 {
					version = parts[0]
				}
				if version != "" {
					break
				}
			}
		}
	}

	// Fallback: detect version from directory structure (no Java needed)
	if version == "" {
		version = fallbackDetectVersion(sparkHome, "spark-core_")
	}

	if version == "" {
		return results
	}

	status := "stopped"
	if checkProcessRunning("org.apache.spark.deploy.master.Master") ||
		checkProcessRunning("org.apache.spark.deploy.worker.Worker") {
		status = "running"
	}
	results = append(results, DetectedSoftware{
		Type:        "spark",
		Name:        "Spark " + version,
		Version:     version,
		InstallPath: sparkHome,
		EnvVar:      sparkHome,
		Status:      status,
	})
	return results
}

// DetectFlink finds installed Flink on the system
func DetectFlink() []DetectedSoftware {
	var results []DetectedSoftware

	flinkHome := readEnvFromProfileD("FLINK_HOME", "flink_home.sh")

	flinkBin := "flink"
	if flinkHome != "" {
		flinkBin = flinkHome + "/bin/flink"
	}

	version := ""
	out, err := runCmdWithJava(flinkBin, "--version")
	if err == nil || flinkHome != "" {
		versionOutput := string(out)
		for _, line := range strings.Split(versionOutput, "\n") {
			line = strings.TrimSpace(line)
			if strings.Contains(line, "Version:") {
				after := strings.TrimSpace(strings.SplitN(line, "Version:", 2)[1])
				version = strings.TrimRight(strings.Split(after, ",")[0], " ")
				break
			}
			for _, word := range strings.Fields(line) {
				if len(word) > 0 && word[0] >= '0' && word[0] <= '9' && strings.Count(word, ".") >= 1 {
					version = word
					break
				}
			}
			if version != "" {
				break
			}
		}
	}

	// Fallback: detect version from directory structure (no Java needed)
	if version == "" {
		version = fallbackDetectVersion(flinkHome, "flink-dist-")
	}

	if version == "" {
		return results
	}

	status := "stopped"
	if checkProcessRunning("org.apache.flink.runtime.entrypoint.StandaloneSessionClusterEntrypoint") ||
		checkProcessRunning("org.apache.flink.runtime.taskexecutor.TaskManagerRunner") {
		status = "running"
	}
	results = append(results, DetectedSoftware{
		Type:        "flink",
		Name:        "Flink " + version,
		Version:     version,
		InstallPath: flinkHome,
		EnvVar:      flinkHome,
		Status:      status,
	})
	return results
}

// DetectZookeeper finds installed Zookeeper on the system
func DetectZookeeper() []DetectedSoftware {
	var results []DetectedSoftware

	zkHome := readEnvFromProfileD("ZOOKEEPER_HOME", "zookeeper_home.sh")
	// Also check ZK_HOME (used by some installers)
	if zkHome == "" {
		zkHome = readEnvFromProfileD("ZK_HOME", "zk_home.sh")
	}

	zkBin := "zkServer.sh"
	if zkHome != "" {
		zkBin = zkHome + "/bin/zkServer.sh"
	}

	version := ""
	out, err := runCmdWithJava(zkBin, "version")
	if err == nil || zkHome != "" {
		versionOutput := string(out)
		for _, line := range strings.Split(versionOutput, "\n") {
			line = strings.TrimSpace(line)
			for _, word := range strings.Fields(line) {
				if len(word) > 0 && word[0] >= '0' && word[0] <= '9' && strings.Count(word, ".") >= 1 {
					clean := strings.TrimRight(word, ",-;")
					version = clean
					break
				}
			}
			if version != "" {
				break
			}
		}
	}

	// Fallback: detect version from directory structure (no Java needed)
	if version == "" {
		version = fallbackDetectVersion(zkHome, "zookeeper-")
	}

	if version == "" {
		return results
	}

	status := "stopped"
	if checkProcessRunning("org.apache.zookeeper.server.quorum.QuorumPeerMain") ||
		checkProcessRunning("org.apache.zookeeper.server.ZooKeeperServerMain") {
		status = "running"
	}
	results = append(results, DetectedSoftware{
		Type:        "zookeeper",
		Name:        "Zookeeper " + version,
		Version:     version,
		InstallPath: zkHome,
		EnvVar:      zkHome,
		Status:      status,
	})
	return results
}

// DetectKafka finds installed Kafka on the system
func DetectKafka() []DetectedSoftware {
	var results []DetectedSoftware

	kafkaHome := readEnvFromProfileD("KAFKA_HOME", "kafka_home.sh")
	if kafkaHome == "" {
		return results
	}

	// Kafka doesn't have a simple --version flag; parse from libs dir
	version := ""
	entries, err := os.ReadDir(kafkaHome + "/libs")
	if err == nil {
		for _, e := range entries {
			name := e.Name()
			// Look for kafka-clients-X.Y.Z.jar
			if strings.HasPrefix(name, "kafka-clients-") && strings.HasSuffix(name, ".jar") {
				version = strings.TrimSuffix(strings.TrimPrefix(name, "kafka-clients-"), ".jar")
				break
			}
		}
	}

	// Fallback: directory name or RELEASE file
	if version == "" {
		version = fallbackDetectVersion(kafkaHome, "kafka-clients-")
	}

	if version == "" {
		return results
	}

	status := "stopped"
	if checkProcessRunning("kafka.Kafka") || checkProcessRunning("kafka.server.KafkaServer") {
		status = "running"
	}
	results = append(results, DetectedSoftware{
		Type:        "kafka",
		Name:        "Kafka " + version,
		Version:     version,
		InstallPath: kafkaHome,
		EnvVar:      kafkaHome,
		Status:      status,
	})
	return results
}

// DetectHBase finds installed HBase on the system
func DetectHBase() []DetectedSoftware {
	var results []DetectedSoftware

	hbaseHome := readEnvFromProfileD("HBASE_HOME", "hbase_home.sh")
	if hbaseHome == "" {
		return results
	}

	version := ""
	hbaseBin := hbaseHome + "/bin/hbase"
	out, err := runCmdWithJava(hbaseBin, "version")
	if err == nil {
		versionOutput := string(out)
		for _, line := range strings.Split(versionOutput, "\n") {
			line = strings.TrimSpace(line)
			if strings.HasPrefix(line, "HBase ") {
				v := strings.TrimPrefix(line, "HBase ")
				version = strings.Split(v, "-")[0]
				break
			}
			for _, word := range strings.Fields(line) {
				if len(word) > 0 && word[0] >= '0' && word[0] <= '9' && strings.Count(word, ".") >= 1 {
					version = strings.Split(strings.TrimRight(word, ",-;"), "-")[0]
					break
				}
			}
			if version != "" {
				break
			}
		}
	}

	// Fallback: detect version from directory structure (no Java needed)
	if version == "" {
		version = fallbackDetectVersion(hbaseHome, "hbase-common-")
	}

	if version == "" {
		return results
	}

	status := "stopped"
	if checkProcessRunning("org.apache.hadoop.hbase.master.HMaster") ||
		checkProcessRunning("org.apache.hadoop.hbase.regionserver.HRegionServer") {
		status = "running"
	}
	results = append(results, DetectedSoftware{
		Type:        "hbase",
		Name:        "HBase " + version,
		Version:     version,
		InstallPath: hbaseHome,
		EnvVar:      hbaseHome,
		Status:      status,
	})
	return results
}

// DetectFlume finds installed Flume on the system
func DetectFlume() []DetectedSoftware {
	var results []DetectedSoftware

	flumeHome := readEnvFromProfileD("FLUME_HOME", "flume_home.sh")
	if flumeHome == "" {
		return results
	}

	version := ""
	flumeBin := flumeHome + "/bin/flume-ng"
	out, err := runCmdWithJava(flumeBin, "version")
	if err == nil {
		versionOutput := string(out)
		for _, line := range strings.Split(versionOutput, "\n") {
			line = strings.TrimSpace(line)
			if strings.Contains(line, "Flume") {
				for _, word := range strings.Fields(line) {
					if len(word) > 0 && word[0] >= '0' && word[0] <= '9' && strings.Count(word, ".") >= 1 {
						version = strings.TrimRight(word, ",-;")
						break
					}
				}
			}
			if version != "" {
				break
			}
		}
	}

	// Fallback: detect version from directory structure (no Java needed)
	if version == "" {
		version = fallbackDetectVersion(flumeHome, "flume-ng-core-")
	}

	if version == "" {
		return results
	}

	status := "stopped"
	if checkProcessRunning("org.apache.flume.node.Application") {
		status = "running"
	}
	results = append(results, DetectedSoftware{
		Type:        "flume",
		Name:        "Flume " + version,
		Version:     version,
		InstallPath: flumeHome,
		EnvVar:      flumeHome,
		Status:      status,
	})
	return results
}

// DetectRedis finds installed Redis on the system
func DetectRedis() []DetectedSoftware {
	var results []DetectedSoftware

	// Try redis-server --version (works for both pkg and source installs)
	out, err := exec.Command("redis-server", "--version").CombinedOutput()
	if err != nil {
		return results
	}

	// "Redis server v=7.0.15 sha=..."
	versionOutput := strings.TrimSpace(string(out))
	version := ""
	for _, part := range strings.Fields(versionOutput) {
		if strings.HasPrefix(part, "v=") {
			version = strings.TrimPrefix(part, "v=")
			break
		}
	}
	if version == "" {
		return results
	}

	status := "stopped"
	if checkServiceActive("redis", "redis-server") {
		status = "running"
	}

	// Try to find install path (skip system dirs to avoid dangerous uninstall)
	installPath := ""
	if binPath, err := exec.Command("which", "redis-server").Output(); err == nil {
		p := strings.TrimSpace(string(binPath))
		dir := filepath.Dir(filepath.Dir(p)) // /usr/local/bin/redis-server -> /usr/local
		// Only use custom install paths, not system dirs
		if dir != "" && dir != "/" && dir != "/usr" && dir != "/usr/local" {
			installPath = dir
		}
	}

	results = append(results, DetectedSoftware{
		Type:        "redis",
		Name:        "Redis " + version,
		Version:     version,
		InstallPath: installPath,
		EnvVar:      "",
		Status:      status,
	})
	return results
}

// DetectAnaconda finds installed Anaconda/Miniconda on the system
func DetectAnaconda() []DetectedSoftware {
	var results []DetectedSoftware

	condaHome := readEnvFromProfileD("CONDA_HOME", "conda_home.sh")

	// Also check common installation paths
	if condaHome == "" {
		candidates := []string{
			"/opt/module/anaconda3",
			"/opt/anaconda3",
			"/opt/module/miniconda3",
			"/root/anaconda3",
			"/root/miniconda3",
		}
		for _, c := range candidates {
			if _, err := os.Stat(c + "/bin/conda"); err == nil {
				condaHome = c
				break
			}
		}
	}

	if condaHome == "" {
		return results
	}

	condaBin := condaHome + "/bin/conda"
	out, err := exec.Command(condaBin, "--version").CombinedOutput()
	if err != nil {
		return results
	}

	// "conda 24.1.0"
	versionOutput := strings.TrimSpace(string(out))
	version := ""
	parts := strings.Fields(versionOutput)
	if len(parts) >= 2 {
		version = parts[len(parts)-1]
	}
	if version == "" {
		return results
	}

	// Determine if Anaconda or Miniconda
	name := "Anaconda " + version
	if strings.Contains(strings.ToLower(condaHome), "miniconda") {
		name = "Miniconda " + version
	}

	results = append(results, DetectedSoftware{
		Type:        "anaconda",
		Name:        name,
		Version:     version,
		InstallPath: condaHome,
		EnvVar:      condaHome,
		Status:      "",
	})
	return results
}

// ==================== Aggregate ====================

// DetectAllSoftware detects all known software
func DetectAllSoftware() []DetectedSoftware {
	var all []DetectedSoftware
	all = append(all, DetectJDK()...)
	all = append(all, DetectHadoop()...)
	all = append(all, DetectMySQL()...)
	all = append(all, DetectSpark()...)
	all = append(all, DetectFlink()...)
	all = append(all, DetectZookeeper()...)
	all = append(all, DetectKafka()...)
	all = append(all, DetectHBase()...)
	all = append(all, DetectFlume()...)
	all = append(all, DetectRedis()...)
	all = append(all, DetectAnaconda()...)
	if len(all) > 0 {
		log.Printf("[DETECT] 检测到 %d 个软件", len(all))
	}
	return all
}
