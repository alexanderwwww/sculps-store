package main

import (
	"bytes"
	"context"
	"fmt"
	"io"
	"net/http"
	"os"
	"os/exec"
	"runtime"
	"strings"
	"time"
)

// Self-update (AGENTS rule 35): the relay publishes the current build number at
// /download/version.txt. If it differs from this build in EITHER direction, the
// published exe is the truth: download it, swap it in, start it, exit.

func assetName() string {
	if runtime.GOOS == "windows" {
		return "reach.exe"
	}
	return "reach-" + runtime.GOOS
}

func exeMagic() []byte {
	if runtime.GOOS == "windows" {
		return []byte("MZ")
	}
	return []byte("\x7fELF")
}

func updateLoop(base string, p *platform) {
	if build == "dev" || os.Getenv("REACH_NO_UPDATE") != "" {
		return
	}
	every := 10 * time.Minute
	if v := os.Getenv("REACH_UPDATE_EVERY"); v != "" {
		if d, err := time.ParseDuration(v); err == nil {
			every = d
		}
	}
	time.Sleep(3 * time.Second)
	for {
		if err := checkUpdate(base, p); err != nil {
			p.Status("update check: " + short(err))
		}
		time.Sleep(every)
	}
}

func httpGet(ctx context.Context, url string, limit int64) ([]byte, error) {
	req, err := http.NewRequestWithContext(ctx, "GET", url, nil)
	if err != nil {
		return nil, err
	}
	req.Header.Set("Cache-Control", "no-cache")
	resp, err := http.DefaultClient.Do(req)
	if err != nil {
		return nil, err
	}
	defer resp.Body.Close()
	if resp.StatusCode != 200 {
		return nil, fmt.Errorf("%s: HTTP %d", url, resp.StatusCode)
	}
	return io.ReadAll(io.LimitReader(resp.Body, limit))
}

func checkUpdate(base string, p *platform) error {
	ctx, cancel := context.WithTimeout(context.Background(), 5*time.Minute)
	defer cancel()
	vb, err := httpGet(ctx, base+"/download/version.txt?b="+build, 64)
	if err != nil {
		return err
	}
	remote := strings.TrimSpace(string(vb))
	if remote == "" || remote == build {
		return nil
	}
	p.Status(fmt.Sprintf("updating build %s -> %s ...", build, remote))
	bin, err := httpGet(ctx, base+"/download/"+assetName()+"?v="+remote, 64<<20)
	if err != nil {
		return err
	}
	if len(bin) < 1<<20 || !bytes.HasPrefix(bin, exeMagic()) {
		return fmt.Errorf("downloaded file is not a program (%d bytes)", len(bin))
	}
	exe, err := os.Executable()
	if err != nil {
		return err
	}
	newPath, oldPath := exe+".new", exe+".old"
	if err := os.WriteFile(newPath, bin, 0o755); err != nil {
		return err
	}
	_ = os.Remove(oldPath)
	// Windows lets a running exe be renamed (not deleted), so: current -> .old, new -> current.
	if err := os.Rename(exe, oldPath); err != nil {
		os.Remove(newPath)
		return err
	}
	if err := os.Rename(newPath, exe); err != nil {
		_ = os.Rename(oldPath, exe)
		return err
	}
	releaseInstance()
	cmd := exec.Command(exe, "--updated")
	cmd.Stdin, cmd.Stdout, cmd.Stderr = os.Stdin, os.Stdout, os.Stderr
	cmd.Env = os.Environ()
	if err := cmd.Start(); err != nil {
		// put the old build back so the next double-click still works
		_ = os.Rename(exe, newPath)
		_ = os.Rename(oldPath, exe)
		return err
	}
	p.Status("updated to build " + remote + ", restarting")
	os.Exit(0)
	return nil
}

// cleanupOld removes the previous build left behind by an update.
func cleanupOld() {
	exe, err := os.Executable()
	if err != nil {
		return
	}
	for i := 0; i < 20; i++ {
		err := os.Remove(exe + ".old")
		if err == nil || os.IsNotExist(err) {
			return
		}
		time.Sleep(250 * time.Millisecond) // the old process may still be exiting
	}
}
