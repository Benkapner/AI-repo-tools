package cli

import (
	"fmt"
	"net/http"
	"os"
	"strings"

	"github.com/Benkapner/AI-repo-tools/internal/github"
	"github.com/spf13/cobra"
)

const (
	defaultAppID    = "4084662"
	defaultRegion   = "us-east5"
	toolsRepo       = "Benkapner/AI-repo-tools"
	callerURL       = "https://raw.githubusercontent.com/" + toolsRepo + "/main/caller-template/release.yml"
	workflowPath    = ".github/workflows/art-release.yml"
)

type setupConfig struct {
	repo           string
	gcpProject     string
	gcpWIFProvider string
	gcpRegion      string
	appKeyPath     string
}

func NewSetupCmd() *cobra.Command {
	var cfg setupConfig

	cmd := &cobra.Command{
		Use:   "setup <org/repo>",
		Short: "Install art-release on a repository",
		Long: `Set up the art-release agent on a GitHub repository.

This configures the repository with the necessary secrets, variables, and
workflow file to enable the /art-release command on merged PRs.

Prerequisites:
  - GH_TOKEN env var (fine-grained PAT with Contents, Secrets, Variables, Workflows permissions)
  - art-release GitHub App installed on the repo
  - GCP project with Claude models enabled in Vertex AI
  - IAM binding for the repo's WIF principal with roles/aiplatform.user`,
		Args: cobra.ExactArgs(1),
		RunE: func(cmd *cobra.Command, args []string) error {
			cfg.repo = args[0]
			return runSetup(cfg)
		},
	}

	cmd.Flags().StringVar(&cfg.gcpProject, "gcp-project", "", "GCP project ID for Vertex AI inference (required)")
	cmd.Flags().StringVar(&cfg.gcpWIFProvider, "gcp-wif-provider", "", "GCP Workload Identity Federation provider (required)")
	cmd.Flags().StringVar(&cfg.gcpRegion, "gcp-region", defaultRegion, "GCP region for Vertex AI")
	cmd.Flags().StringVar(&cfg.appKeyPath, "app-private-key", "", "Path to the art-release GitHub App .pem file (required)")

	cmd.MarkFlagRequired("gcp-project")
	cmd.MarkFlagRequired("gcp-wif-provider")
	cmd.MarkFlagRequired("app-private-key")

	return cmd
}

func runSetup(cfg setupConfig) error {
	if !strings.Contains(cfg.repo, "/") {
		return fmt.Errorf("repository must be in org/repo format")
	}

	fmt.Printf("-> Setting up art-release for %s\n\n", cfg.repo)

	// Preflight checks
	fmt.Println("  * Checking prerequisites")

	token, err := github.GetToken()
	if err != nil {
		return fmt.Errorf("  ! %w", err)
	}
	if token == "" {
		return fmt.Errorf("  ! no GitHub token found")
	}

	if err := github.CheckRepoExists(cfg.repo); err != nil {
		return fmt.Errorf("  ! %w", err)
	}

	appKey, err := os.ReadFile(cfg.appKeyPath)
	if err != nil {
		return fmt.Errorf("  ! cannot read private key file: %w", err)
	}

	fmt.Println("  + Prerequisites OK")
	fmt.Println()

	// Set secrets
	fmt.Println("  * Configuring repository secrets")

	secrets := map[string]string{
		"ART_GCP_PROJECT_ID":   cfg.gcpProject,
		"ART_GCP_WIF_PROVIDER": cfg.gcpWIFProvider,
		"ART_APP_ID":           defaultAppID,
		"ART_APP_PRIVATE_KEY":  string(appKey),
	}

	for name, value := range secrets {
		if err := github.SetSecret(cfg.repo, name, value); err != nil {
			return fmt.Errorf("  ! failed to set secret %s: %w", name, err)
		}
	}
	fmt.Printf("  + Set %d repository secrets\n", len(secrets))

	// Set variables
	fmt.Println("  * Configuring repository variables")

	if err := github.SetVariable(cfg.repo, "ART_GCP_REGION", cfg.gcpRegion); err != nil {
		return fmt.Errorf("  ! failed to set variable ART_GCP_REGION: %w", err)
	}
	fmt.Println("  + Set 1 repository variable")

	// Write caller workflow
	fmt.Println("  * Writing caller workflow")

	callerContent, err := fetchCallerTemplate()
	if err != nil {
		return fmt.Errorf("  ! failed to fetch caller template: %w", err)
	}

	if err := github.WriteWorkflowFile(
		cfg.repo,
		workflowPath,
		callerContent,
		"chore: add art-release caller workflow",
	); err != nil {
		return fmt.Errorf("  ! failed to write workflow file: %w", err)
	}
	fmt.Println("  + Wrote workflow file")

	fmt.Println()
	fmt.Printf("  + Setup complete for %s\n", cfg.repo)
	fmt.Println()
	fmt.Println("  Usage: comment /art-release on any merged PR to start a release.")
	fmt.Println()
	fmt.Println("  Note: IAM policy changes may take up to 7 minutes to propagate.")
	fmt.Println("  If branch protection is enabled, add art-release[bot] to the bypass list.")

	return nil
}

func fetchCallerTemplate() (string, error) {
	resp, err := http.Get(callerURL)
	if err != nil {
		return "", fmt.Errorf("HTTP request failed: %w", err)
	}
	defer resp.Body.Close()

	if resp.StatusCode != 200 {
		return "", fmt.Errorf("unexpected status %d fetching caller template", resp.StatusCode)
	}

	body := make([]byte, 0, 4096)
	buf := make([]byte, 1024)
	for {
		n, err := resp.Body.Read(buf)
		body = append(body, buf[:n]...)
		if err != nil {
			break
		}
	}

	return string(body), nil
}
