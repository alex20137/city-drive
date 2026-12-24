using System.IO;
using UnrealBuildTool;

public class CityDrive : ModuleRules
{
	public CityDrive(ReadOnlyTargetRules Target) : base(Target)
	{
		PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;

		// The simulation must give the same result in every build, so no fast maths.
		FPSemantics = FPSemanticsMode.Precise;
		CppStandard = CppStandardVersion.Cpp20;

		// Each core source is a separate file with its own private helpers, and so are the wrappers.
		bUseUnity = false;

		// The driving core stays in unreal/core. The build tool only compiles .cpp files inside a module's own folder,
		// so Source/CityDrive/Core holds one-line files that include the real ones: nothing is copied.
		// The core shares this module because it exports no symbols, and a separate module would need that on Windows.
		string Core = Path.GetFullPath(Path.Combine(ModuleDirectory, "..", "..", "..", "core"));
		if (!File.Exists(Path.Combine(Core, "src", "Sim.cpp")))
		{
			throw new BuildException("The driving core was not found at {0}. Keep the CityDrive folder next to unreal/core.", Core);
		}
		PrivateIncludePaths.Add(Core);
		PublicIncludePaths.Add(Path.Combine(Core, "include"));
		PublicIncludePaths.Add(ModuleDirectory);

		PublicDependencyModuleNames.AddRange(new string[] { "Core", "CoreUObject", "Engine", "InputCore", "EnhancedInput", "RHI", "RenderCore", "Slate", "SlateCore", "AudioMixer" });
		PrivateDependencyModuleNames.AddRange(new string[] { "MeshDescription", "StaticMeshDescription", "MeshConversion" });  // Stream/CityKit.cpp
	}
}
