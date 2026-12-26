using System.IO.Compression;
using System.Reflection;
using System;
using System.Diagnostics;
using System.IO;
using System.Windows.Forms;
[assembly: AssemblyTitle("我真的特别爱你")]
[assembly: AssemblyProduct("我真的特别爱你")]
[assembly: AssemblyCompany("9920184")]
[assembly: AssemblyCopyright("© 9920184")]
[assembly: AssemblyDescription("我真的特别爱你 · 9920184")]
[assembly: AssemblyVersion("7.0.0.0")]
[assembly: AssemblyFileVersion("7.0.0.0")]
class One{
 [STAThread] static int Main(string[] args){
  bool check=args.Length==1 && args[0]=="--check";
  string data=Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),"LoveYou9920184");
  string tmp=Path.Combine(Path.GetTempPath(),"LoveYou-"+Guid.NewGuid().ToString("N"));
  string log=Path.Combine(data,check?"check.log":"last-error.log");
  try{
   Directory.CreateDirectory(data);
   Directory.CreateDirectory(tmp);
   using(var stream=Assembly.GetExecutingAssembly().GetManifestResourceStream("app"))
   using(var zip=new ZipArchive(stream,ZipArchiveMode.Read)){
    foreach(var e in zip.Entries){
     string file=Path.GetFullPath(Path.Combine(tmp,e.FullName));
     if(!file.StartsWith(tmp+Path.DirectorySeparatorChar,StringComparison.OrdinalIgnoreCase))throw new InvalidDataException();
     Directory.CreateDirectory(Path.GetDirectoryName(file));
     e.ExtractToFile(file);
    }
   }
   string cwd=Path.Combine(tmp,"v7"), words=Path.Combine(data,"keywords.txt");
   if(!File.Exists(words))File.Copy(Path.Combine(cwd,"keywords.txt"),words);
   var info=new ProcessStartInfo(Path.Combine(tmp,@"python\python.exe"),"-I -B -X utf8 start.py"+(check?" --check":""));
   info.WorkingDirectory=cwd;info.UseShellExecute=false;info.CreateNoWindow=true;
   info.EnvironmentVariables["LOVE_KEYWORDS"]=words;
   info.RedirectStandardError=true;info.RedirectStandardOutput=true;
   info.StandardOutputEncoding=info.StandardErrorEncoding=System.Text.Encoding.UTF8;
   using(var child=Process.Start(info)){
    var o=child.StandardOutput.ReadToEndAsync();var err=child.StandardError.ReadToEndAsync();
    child.WaitForExit();
    string msg=o.Result+err.Result;
    string errors=Path.Combine(cwd,"error.log");
    if(File.Exists(errors))msg+=File.ReadAllText(errors);
    if(check||child.ExitCode!=0||File.Exists(errors))File.WriteAllText(log,msg);
    if(!check && child.ExitCode!=0)MessageBox.Show("程序异常退出，日志："+log,"我真的特别爱你");
    return child.ExitCode;
   }
  }catch(Exception ex){
   if(!check)MessageBox.Show(ex.Message,"我真的特别爱你");
   try{File.WriteAllText(log,ex.ToString());}catch{}
   return 1;
  }finally{
   try{Directory.Delete(tmp,true);}catch{}
  }
 }
}

