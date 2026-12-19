//! Ansicht für den SolidCraft-Builddienst, in Rust nach WebAssembly kompiliert.
//!
//! Der Browser rechnet hier keine CAD-Geometrie: er bekommt das fertige Dreiecksnetz (GLB),
//! das der Server mit solidcraft-cli gebaut hat, und zeichnet es nur per WebGL2.
//!
//! JavaScript-Schnittstelle:
//!   start(canvas)       Renderschleife auf dem Canvas starten (einmal)
//!   load_glb(bytes)     neues Modell anzeigen (Kamera wird passend gesetzt)

use std::cell::RefCell;
use three_d::*;
use wasm_bindgen::prelude::*;

thread_local! {
    /// Das zuletzt übergebene GLB, bis die Renderschleife es abholt.
    static PENDING: RefCell<Option<Vec<u8>>> = const { RefCell::new(None) };
}

/// Neues Modell (GLB-Bytes vom Server) anzeigen.
#[wasm_bindgen]
pub fn load_glb(bytes: &[u8]) {
    PENDING.with(|p| *p.borrow_mut() = Some(bytes.to_vec()));
}

/// Kanten, an denen zwei Flächen mit mehr als ~20° aufeinandertreffen, plus offene Ränder.
/// So sieht das Netz aus wie in einem CAD-Programm und nicht wie ein glatter Klumpen.
fn feature_edges(cpu: &CpuModel) -> Vec<(Vec3, Vec3)> {
    use std::collections::HashMap;
    type Key = (i64, i64, i64);
    let key = |p: Vec3| -> Key { ((p.x * 1e7).round() as i64, (p.y * 1e7).round() as i64, (p.z * 1e7).round() as i64) };
    let mut map: HashMap<(Key, Key), (Vec3, Vec3, Vec<Vec3>)> = HashMap::new();
    for prim in &cpu.geometries {
        let three_d_asset::Geometry::Triangles(mesh) = &prim.geometry else { continue };
        let pos: Vec<Vec3> = mesh.positions.to_f32().into_iter()
            .map(|p| (prim.transformation * p.extend(1.0)).truncate()).collect();
        let idx: Vec<u32> = mesh.indices.to_u32().unwrap_or_else(|| (0..pos.len() as u32).collect());
        for t in idx.chunks_exact(3) {
            let (a, b, c) = (pos[t[0] as usize], pos[t[1] as usize], pos[t[2] as usize]);
            let n = (b - a).cross(c - a);
            if n.magnitude2() == 0.0 { continue; }
            let n = n.normalize();
            for (p, q) in [(a, b), (b, c), (c, a)] {
                let (kp, kq) = (key(p), key(q));
                let k = if kp < kq { (kp, kq) } else { (kq, kp) };
                map.entry(k).or_insert_with(|| (p, q, Vec::new())).2.push(n);
            }
        }
    }
    map.into_values()
        .filter(|(_, _, ns)| ns.len() == 1 || (ns.len() >= 2 && ns[0].dot(ns[1]) < 0.94))
        .map(|(p, q, _)| (p, q))
        .collect()
}

fn edge_transform(p: Vec3, q: Vec3) -> Mat4 {
    Mat4::from_translation(p)
        * Mat4::from(Quat::from_arc(vec3(1.0, 0.0, 0.0), (q - p).normalize(), None))
        * Mat4::from_nonuniform_scale((q - p).magnitude(), 1.0, 1.0)
}

type Loaded = (Model<PhysicalMaterial>, Gm<InstancedMesh, ColorMaterial>, AxisAlignedBoundingBox);

fn parse_glb(context: &Context, bytes: Vec<u8>) -> Result<Loaded, String> {
    let mut raw = three_d_asset::io::RawAssets::new();
    raw.insert("modell.glb", bytes);
    let cpu: CpuModel = raw.deserialize("modell.glb").map_err(|e| e.to_string())?;
    let mut model = Model::<PhysicalMaterial>::new(context, &cpu).map_err(|e| e.to_string())?;
    let mut aabb = AxisAlignedBoundingBox::EMPTY;
    for part in model.iter_mut() {
        // Einheitliches neutrales Material, damit Formen gut lesbar sind
        part.material.albedo = Srgba::new(160, 168, 182, 255);
        part.material.metallic = 0.1;
        part.material.roughness = 0.55;
        part.material.render_states.cull = Cull::None;
        aabb.expand_with_aabb(part.aabb());
    }
    let radius = aabb.size().magnitude() * 0.0012;
    let mut cylinder = CpuMesh::cylinder(6);
    cylinder.transform(Mat4::from_nonuniform_scale(1.0, radius, radius)).map_err(|e| e.to_string())?;
    let edges = feature_edges(&cpu);
    let instances = Instances {
        transformations: edges.iter().map(|&(p, q)| edge_transform(p, q)).collect(),
        ..Default::default()
    };
    let lines = Gm::new(
        InstancedMesh::new(context, &instances, &cylinder),
        ColorMaterial { color: Srgba::new(40, 46, 60, 255), ..Default::default() },
    );
    Ok((model, lines, aabb))
}

/// Renderschleife auf dem gegebenen Canvas starten.
#[wasm_bindgen]
pub fn start(canvas: web_sys::HtmlCanvasElement) -> Result<(), JsValue> {
    console_error_panic_hook::set_once();
    let window = Window::new(WindowSettings {
        title: "SolidCraft".into(),
        canvas: Some(canvas),
        surface_settings: SurfaceSettings { multisamples: 4, ..Default::default() },
        ..Default::default()
    })
    .map_err(|e| JsValue::from_str(&e.to_string()))?;
    let context = window.gl();

    let mut camera = Camera::new_perspective(
        window.viewport(),
        vec3(0.06, 0.05, 0.08),
        vec3(0.0, 0.0, 0.0),
        vec3(0.0, 1.0, 0.0), // glTF ist Y-oben
        degrees(40.0),
        0.001,
        100.0,
    );
    let mut control = OrbitControl::new(vec3(0.0, 0.0, 0.0), 0.005, 50.0);
    let ambient = AmbientLight::new(&context, 0.35, Srgba::WHITE);
    let mut key = DirectionalLight::new(&context, 1.8, Srgba::WHITE, vec3(-1.0, -1.0, -1.0));
    let mut fill = DirectionalLight::new(&context, 0.7, Srgba::WHITE, vec3(1.0, 0.4, 0.8));
    let mut model: Option<Loaded> = None;

    window.render_loop(move |mut frame_input| {
        if let Some(bytes) = PENDING.with(|p| p.borrow_mut().take()) {
            match parse_glb(&context, bytes) {
                Ok(loaded) => {
                    let aabb = loaded.2;
                    let center = aabb.center();
                    let r = aabb.size().magnitude().max(1e-6); // GLB ist in Metern
                    camera.set_view(center + vec3(0.9, 0.7, 1.1).normalize() * r * 2.3, center, vec3(0.0, 1.0, 0.0));
                    camera.set_perspective_projection(degrees(40.0), r / 200.0, r * 50.0);
                    control = OrbitControl::new(center, r * 0.05, r * 20.0);
                    model = Some(loaded);
                }
                Err(e) => web_sys::console::error_1(&format!("GLB nicht lesbar: {e}").into()),
            }
        }
        camera.set_viewport(frame_input.viewport);
        control.handle_events(&mut camera, &mut frame_input.events);
        // Licht dreht mit der Kamera: Hauptlicht von oben links vorn, Aufhellung von rechts.
        // So haben die sichtbaren Flächen immer unterschiedliche Helligkeit.
        let (fwd, right, up) = (camera.view_direction(), camera.right_direction(), camera.up_orthogonal());
        key.direction = (fwd + right * 0.6 - up * 0.9).normalize();
        fill.direction = (fwd - right * 0.9 + up * 0.2).normalize();

        let lights: [&dyn Light; 3] = [&ambient, &key, &fill];
        let screen = frame_input.screen();
        screen.clear(ClearState::color_and_depth(0.93, 0.94, 0.95, 1.0, 1.0));
        if let Some((m, lines, _)) = &model {
            screen.render(&camera, m.into_iter().chain(lines), &lights);
        }
        FrameOutput::default()
    });
    Ok(())
}
