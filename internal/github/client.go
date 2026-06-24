package github

import (
	"encoding/base64"
	"encoding/json"
	"fmt"
	"os"
	"os/exec"
	"strings"
)

func GetToken() (string, error) {
	if token := os.Getenv("GH_TOKEN"); token != "" {
		return token, nil
	}
	if token := os.Getenv("GITHUB_TOKEN"); token != "" {
		return token, nil
	}
	out, err := exec.Command("gh", "auth", "token").Output()
	if err != nil {
		return "", fmt.Errorf("no GitHub token found: set GH_TOKEN, GITHUB_TOKEN, or run 'gh auth login'")
	}
	return strings.TrimSpace(string(out)), nil
}

func SetSecret(repo, name, value string) error {
	cmd := exec.Command("gh", "secret", "set", name, "--repo", repo)
	cmd.Stdin = strings.NewReader(value)
	cmd.Stdout = os.Stdout
	cmd.Stderr = os.Stderr
	return cmd.Run()
}

func SetVariable(repo, name, value string) error {
	setCmd := exec.Command("gh", "variable", "set", name, "--repo", repo, "--body", value)
	setCmd.Stdout = os.Stdout
	setCmd.Stderr = os.Stderr
	if err := setCmd.Run(); err != nil {
		return err
	}
	return nil
}

type FileContent struct {
	SHA string `json:"sha"`
}

func WriteWorkflowFile(repo, path, content, message string) error {
	encoded := base64.StdEncoding.EncodeToString([]byte(content))

	sha, _ := getFileSHA(repo, path)

	args := []string{
		"api", fmt.Sprintf("repos/%s/contents/%s", repo, path),
		"--method", "PUT",
		"--field", fmt.Sprintf("message=%s", message),
		"--field", fmt.Sprintf("content=%s", encoded),
		"--field", "branch=main",
	}
	if sha != "" {
		args = append(args, "--field", fmt.Sprintf("sha=%s", sha))
	}

	cmd := exec.Command("gh", args...)
	cmd.Stdout = os.Stdout
	cmd.Stderr = os.Stderr
	return cmd.Run()
}

func getFileSHA(repo, path string) (string, error) {
	out, err := exec.Command(
		"gh", "api",
		fmt.Sprintf("repos/%s/contents/%s", repo, path),
		"--jq", ".sha",
	).Output()
	if err != nil {
		return "", err
	}
	return strings.TrimSpace(string(out)), nil
}

func CheckRepoExists(repo string) error {
	out, err := exec.Command("gh", "repo", "view", repo, "--json", "name").Output()
	if err != nil {
		return fmt.Errorf("repository %s not found or not accessible", repo)
	}
	var result map[string]interface{}
	if err := json.Unmarshal(out, &result); err != nil {
		return fmt.Errorf("unexpected response from GitHub API")
	}
	return nil
}
