using System;
using System.Diagnostics;
using System.IO;
using System.Text;
using UnityEditor;
using UnityEngine;
using Debug = UnityEngine.Debug;

namespace Cevir.Setup.Editor
{
    /// <summary>
    /// Chevir > Yenilə: downloads the latest changes from GitHub (git pull) into this project folder and
    /// refreshes the assets, so nobody has to open a terminal. Editor-only; it is not part of the app build.
    /// </summary>
    public static class CevirUpdate
    {
        private const int TimeoutMs = 120000;

        [MenuItem("Chevir/Yenilə (GitHub-dan son dəyişiklikləri al)", priority = 2)]
        public static void Pull()
        {
            if (EditorApplication.isPlayingOrWillChangePlaymode)
            {
                EditorUtility.DisplayDialog("Chevir I/O", "Əvvəlcə Play rejimini dayandır, sonra yenidən Yenilə bas.", "OK");
                return;
            }

            string root = Directory.GetParent(Application.dataPath).FullName;
            if (!Directory.Exists(Path.Combine(root, ".git")))
            {
                EditorUtility.DisplayDialog("Chevir I/O",
                    "Bu qovluq git ilə yüklənməyib (məsələn, ZIP kimi endirilib), ona görə Yenilə işləmir.\n\n" +
                    "Layihəni \"git clone https://github.com/aytac-pixel/chevir-io.git\" ilə yüklə.", "OK");
                return;
            }

            int exitCode;
            string output;
            try
            {
                EditorUtility.DisplayProgressBar("Chevir I/O", "GitHub-dan son dəyişikliklər alınır...", 0.5f);
                exitCode = RunGit(root, "pull --ff-only", out output);
            }
            catch (Exception e)
            {
                EditorUtility.ClearProgressBar();
                Debug.LogError("[Chevir] git pull failed to start: " + e.Message);
                EditorUtility.DisplayDialog("Chevir I/O",
                    "Git tapılmadı. Git for Windows qur (https://git-scm.com/download/win), Unity-ni bağlayıb yenidən aç.\n\n" +
                    e.Message, "OK");
                return;
            }
            finally
            {
                EditorUtility.ClearProgressBar();
            }

            if (exitCode == 0)
            {
                Debug.Log("[Chevir] git pull:\n" + output);
                bool upToDate = output.Contains("Already up to date") || output.Contains("Already up-to-date");
                AssetDatabase.Refresh(ImportAssetOptions.ForceUpdate);
                EditorUtility.DisplayDialog("Chevir I/O",
                    upToDate ? "Layihə artıq ən son versiyadadır." : "Yeniləndi! Son dəyişikliklər yükləndi.\n\n" + Trim(output),
                    "OK");
            }
            else
            {
                Debug.LogError("[Chevir] git pull failed (exit " + exitCode + "):\n" + output);
                string hint = exitCode == -1
                    ? "Git cavab vermədi (internetə bax)."
                    : "Çox vaxt səbəb budur: bu kompüterdə dəyişdirilmiş fayllar GitHub-dakı dəyişikliklərlə toqquşur.";
                EditorUtility.DisplayDialog("Chevir I/O",
                    "Yeniləmək alınmadı.\n" + hint + "\n\nGit-in mesajı:\n" + Trim(output), "OK");
            }
        }

        private static int RunGit(string workingDir, string args, out string output)
        {
            var psi = new ProcessStartInfo("git", args)
            {
                WorkingDirectory = workingDir,
                UseShellExecute = false,
                CreateNoWindow = true,
                RedirectStandardOutput = true,
                RedirectStandardError = true,
                StandardOutputEncoding = Encoding.UTF8,
                StandardErrorEncoding = Encoding.UTF8,
            };
            psi.EnvironmentVariables["GIT_TERMINAL_PROMPT"] = "0"; // never wait for a password prompt

            var text = new StringBuilder();
            using (var p = new Process { StartInfo = psi })
            {
                p.OutputDataReceived += (_, e) => { if (e.Data != null) lock (text) text.AppendLine(e.Data); };
                p.ErrorDataReceived += (_, e) => { if (e.Data != null) lock (text) text.AppendLine(e.Data); };
                p.Start();
                p.BeginOutputReadLine();
                p.BeginErrorReadLine();
                if (!p.WaitForExit(TimeoutMs))
                {
                    try { p.Kill(); } catch { /* already exited */ }
                    output = text.ToString();
                    return -1;
                }
                p.WaitForExit(); // flush the async readers
                output = text.ToString().Trim();
                return p.ExitCode;
            }
        }

        private static string Trim(string s)
        {
            const int max = 1200;
            return s.Length <= max ? s : s.Substring(0, max) + "\n...";
        }
    }
}
