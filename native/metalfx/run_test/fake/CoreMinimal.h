// The few engine types MacScaler.cpp uses, so that the plugin's real file can run without Unreal. Test only.
#pragma once
#include <atomic>
#include <cstdint>
#include <cstdio>
#include <functional>
#include <memory>
#include <mutex>
#include <unistd.h>
typedef int32_t int32; typedef uint32_t uint32; typedef uint64_t uint64; typedef char TCHAR;
#define TEXT(x) x
#define THIRD_PARTY_INCLUDES_START
#define THIRD_PARTY_INCLUDES_END
#define DEFINE_LOG_CATEGORY_STATIC(a, b, c)
inline int gQuiet = 0;
#define UE_LOG(cat, level, fmt, ...) do { if (!gQuiet) { printf("   [plugin " #level "] " fmt "\n", ##__VA_ARGS__); } } while (0)
enum class ESPMode { ThreadSafe };
template <class T, ESPMode M = ESPMode::ThreadSafe> struct TSharedRef : std::shared_ptr<T> { TSharedRef(std::shared_ptr<T> p) : std::shared_ptr<T>(std::move(p)) {} };
template <class T, ESPMode M = ESPMode::ThreadSafe> struct TSharedPtr : std::shared_ptr<T> { TSharedPtr() {} TSharedPtr(std::nullptr_t) {} explicit TSharedPtr(T* p) : std::shared_ptr<T>(p) {} };
template <class T> TSharedPtr<T> MakeShareable(T* p) { return TSharedPtr<T>(p); }
template <class T, ESPMode M> struct TSharedFromThis : std::enable_shared_from_this<T> { TSharedRef<T, M> AsShared() { return TSharedRef<T, M>(this->shared_from_this()); } };
template <class T> auto&& MoveTemp(T& x) { return std::move(x); }
template <class T> struct TRefCountPtr { T* p = nullptr; TRefCountPtr() {} TRefCountPtr(T* q) : p(q) { if (p) p->AddRef(); } TRefCountPtr(const TRefCountPtr& o) : p(o.p) { if (p) p->AddRef(); } TRefCountPtr(TRefCountPtr&& o) : p(o.p) { o.p = nullptr; }
  TRefCountPtr& operator=(TRefCountPtr o) { std::swap(p, o.p); return *this; } ~TRefCountPtr() { if (p) p->Release(); } T* operator->() const { return p; } explicit operator bool() const { return p; } };
struct FIntPoint { int32 X = 0, Y = 0; FIntPoint() {} FIntPoint(int32 x, int32 y) : X(x), Y(y) {} };
struct FVector2f { float X = 0, Y = 0; FVector2f() {} FVector2f(float x, float y) : X(x), Y(y) {} static const FVector2f ZeroVector; }; inline const FVector2f FVector2f::ZeroVector;
struct FPlatformProcess { static void Sleep(float s) { usleep(int(s * 1e6)); } };
