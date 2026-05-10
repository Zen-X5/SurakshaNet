"""
Train YOLOv8 on the prepared `datasets/flood_final` dataset.

Usage examples:
  python ai-engine/train_flood.py --data datasets/flood_final/data.yaml --epochs 50 --imgsz 640 --batch 16 --device 0

Notes:
- Requires `ultralytics` (pip install ultralytics).
- For faster experiments use `--weights yolov8n.pt` to start from a lightweight pretrained model.
"""
import argparse
import os
from ultralytics import YOLO


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--data', default='datasets/flood_final/data.yaml')
    p.add_argument('--weights', default='yolov8n.pt')
    p.add_argument('--epochs', type=int, default=50)
    p.add_argument('--imgsz', type=int, default=640)
    p.add_argument('--batch', type=int, default=16)
    p.add_argument('--device', default=None, help='Device id or cpu. e.g. 0 or cpu')
    p.add_argument('--name', default='flood_final_experiment')
    args = p.parse_args()

    if not os.path.exists(args.data):
        raise SystemExit(f'Data YAML not found: {args.data}. Run the conversion script first.')

    print('Training with data=', args.data)
    model = YOLO(args.weights)
    model.train(data=args.data, epochs=args.epochs, imgsz=args.imgsz, batch=args.batch, device=args.device, name=args.name)

if __name__ == '__main__':
    main()
